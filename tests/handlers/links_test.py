"""Tests for the DataLink routes."""

from typing import Any
from unittest.mock import patch

import pytest
from httpx import AsyncClient, Response
from lsst.daf.butler import LabeledButlerFactory
from rubin.gafaelfawr import (
    GafaelfawrDownloadQuota,
    GafaelfawrQuota,
    GafaelfawrUserInfo,
    MockGafaelfawr,
)
from safir.metrics import MockEventPublisher
from safir.testing.data import Data

from datalinker.config import config
from datalinker.dependencies.context import context_dependency

from ..support.butler import get_dataset_uuid


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_links(data: Data, client: AsyncClient) -> None:
    dataset_uuid = get_dataset_uuid(data, "calexp")
    dataset_id = f"butler://dr1/{dataset_uuid}"
    butler_data = data.read_json("butler/datasets")
    content_type = "application/x-votable+xml;content=datalink"

    def check_response(r: Response) -> None:
        assert r.status_code == 200
        lifetime = int(config.links_lifetime.total_seconds())
        assert r.headers["Cache-Control"] == f"max-age={lifetime}"
        assert r.headers["Content-Type"] == content_type
        data.assert_text_matches(r.text, "links/calexp.xml")

    # Use iD to test the IVOA requirement of case insensitive parameters.
    r = await client.get("/api/datalink/links", params={"iD": dataset_id})
    check_response(r)

    # Try with POST instead.
    r = await client.post("/api/datalink/links", data={"iD": dataset_id})
    check_response(r)

    # Check the same with explicit RESPONSEFORMAT.
    for response_format in ("votable", "application/x-votable+xml"):
        r = await client.get(
            "/api/datalink/links",
            params={"id": dataset_id, "responseformat": response_format},
        )
        check_response(r)
        r = await client.post(
            "/api/datalink/links",
            data={"id": dataset_id, "RESPONSEFORMAT": response_format},
        )
        check_response(r)

    # Check that the appropriate metrics events were posted.
    events = context_dependency._events
    assert events
    assert isinstance(events.links, MockEventPublisher)
    event = {
        "username": "some-user",
        "dataset_id": dataset_id,
        "size": butler_data[dataset_uuid]["size"],
    }
    events.links.published.assert_published_all([event] * 6)


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_quota(
    data: Data, client: AsyncClient, mock_gafaelfawr: MockGafaelfawr
) -> None:
    dataset_uuid = get_dataset_uuid(data, "calexp")
    dataset_id = f"butler://dr1/{dataset_uuid}"
    butler_data = data.read_json("butler/datasets")
    size = butler_data[dataset_uuid]["size"]
    user_info = GafaelfawrUserInfo(
        username="some-user",
        quota=GafaelfawrQuota(
            download=GafaelfawrDownloadQuota(datalink=size * 2 - 1)
        ),
    )
    mock_gafaelfawr.set_user_info("some-user", user_info)

    # The first retrieval should work.
    r = await client.get("/api/datalink/links", params={"id": dataset_id})
    assert r.status_code == 200

    # The second retrieval should exceed the quota by 1 byte and fail.
    r = await client.get("/api/datalink/links", params={"id": dataset_id})
    assert r.status_code == 429


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_multiple(data: Data, client: AsyncClient) -> None:
    bad_uuid = "abb90721-3735-477d-ae8c-7726ec118c50"
    butler_data = data.read_json("butler/datasets")
    dataset_uuids = list(butler_data.keys())
    dataset_ids = [f"butler://dr1/{u}" for u in dataset_uuids]

    # Ask for multiple dataset IDs at once, including one that doesn't exist.
    # mypy 2.2.0 has a bug that misdiagnoses a type mismatch with the params
    # type for httpx. Work around it with an Any annotation.
    params: list[tuple[str, Any]] = [("id", i) for i in dataset_ids]
    params.append(("id", f"butler://dr1/{bad_uuid}"))
    r = await client.get("/api/datalink/links", params=params)
    assert r.status_code == 200
    data.assert_text_matches(r.text, "links/multiple.xml")


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_empty(data: Data, client: AsyncClient) -> None:
    r = await client.get("/api/datalink/links")
    assert r.status_code == 200
    data.assert_text_matches(r.text, "links/empty.xml")


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_raw(data: Data, client: AsyncClient) -> None:
    dataset_uuid = get_dataset_uuid(data, "raw")
    dataset_id = f"butler://dr1/{dataset_uuid}"

    r = await client.get("/api/datalink/links", params={"id": dataset_id})
    assert r.status_code == 200
    data.assert_text_matches(r.text, "links/raw.xml")


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_no_cutout(data: Data, client: AsyncClient) -> None:
    dataset_uuid = get_dataset_uuid(data, "calexp")

    # DR2 has no service discovery information for cutouts.
    dataset_id = f"butler://dr2/{dataset_uuid}"

    r = await client.get("/api/datalink/links", params={"id": dataset_id})
    assert r.status_code == 200
    data.assert_text_matches(r.text, "links/calexp-nocutout.xml")


@pytest.mark.usefixtures("mock_butler")
@pytest.mark.asyncio
async def test_errors(data: Data, client: AsyncClient) -> None:
    uuid = "abb90721-3735-477d-ae8c-7726ec118c50"

    # Test an unknown ID, which should return a VOTable error document.
    r = await client.get(
        "/api/datalink/links", params={"id": f"butler://dr1/{uuid}"}
    )
    assert r.status_code == 200
    data.assert_text_matches(r.text, "links/nonexistent.xml")

    # Test a malformed ID and ensure it returns a different VOTable error
    # document with a different error.
    r = await client.get("/api/datalink/links", params={"id": "blah-blah"})
    assert r.status_code == 200
    data.assert_text_matches(r.text, "links/invalid.xml")

    # Test invalid RESPONSEFORMAT. Technically this should also return a
    # VOTable error document, but that is future work.
    r = await client.get(
        "/api/datalink/links",
        params={"id": f"butler://dr1/{uuid}", "responseformat": "text/plain"},
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_bad_repo(data: Data, client: AsyncClient) -> None:
    uuid = "abb90721-3735-477d-ae8c-7726ec118c50"

    # Rather than using the regular mock Butler, mock it out to raise KeyError
    # from the constructor. This simulates an invalid label.
    with patch.object(LabeledButlerFactory, "create_butler") as mock_butler:
        mock_butler.side_effect = KeyError
        r = await client.get(
            "/api/datalink/links",
            params={"id": f"butler://invalid-repo/{uuid}"},
        )
        assert r.status_code == 200
        data.assert_text_matches(r.text, "links/invalid-repo.xml")
