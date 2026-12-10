"""Tests for the datalinker.handlers.external module and routes."""

from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import AsyncClient

from datalinker.config import config


@pytest.mark.asyncio
async def test_get_index(client: AsyncClient) -> None:
    """Test ``GET /api/datalink/``."""
    response = await client.get("/api/datalink/")
    assert response.status_code == 200
    data = response.json()
    metadata = data["metadata"]
    assert metadata["name"] == config.name
    assert isinstance(metadata["version"], str)
    assert isinstance(metadata["description"], str)
    assert isinstance(metadata["repository_url"], str)
    assert isinstance(metadata["documentation_url"], str)


@pytest.mark.asyncio
async def test_cone_search(client: AsyncClient) -> None:
    r = await client.get(
        "/api/datalink/cone_search",
        params={
            "table": "table",
            "ra_col": "ra",
            "dec_col": "dec",
            "ra_val": 57.65657741054437,
            "dec_val": -35.999025781137966,
            "radius": 0.1,
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT * FROM table WHERE CONTAINS(POINT('ICRS',ra,dec),"
                "CIRCLE('ICRS',57.65657741054437,-35.999025781137966,0.1))=1"
            )
        ],
    }

    # Check that some SQL injection is rejected.
    r = await client.get(
        "/api/datalink/cone_search",
        params={
            "table": ";drop table foo;-- ",
            "ra_col": "ra",
            "dec_col": "dec",
            "ra_val": 57.65657741054437,
            "dec_val": -35.999025781137966,
            "radius": 0.1,
        },
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_timeseries(client: AsyncClient) -> None:
    r = await client.get(
        "/api/datalink/timeseries",
        params={
            "id": 18446744073709551617,
            "table": "dp02_dc2_catalogs.ForcedSource",
            "id_column": "objectId",
            "detail": "full",
            "join_time_column": "dp02_dc2_catalogs.CcdVisit.expMidptMJD",
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT t.expMidptMJD,s.* FROM dp02_dc2_catalogs.ForcedSource"
                " AS s JOIN dp02_dc2_catalogs.CcdVisit AS t"
                " ON s.ccdVisitId = t.ccdVisitId"
                " WHERE s.objectId = 18446744073709551617"
            )
        ],
    }

    r = await client.get(
        "/api/datalink/timeseries",
        params={
            "id": 18446744073709551617,
            "table": "dp02_dc2_catalogs.DiaSource",
            "id_column": "diaObjectId",
            "band_column": "filterName",
            "detail": "full",
            "band": "u",
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT s.* FROM dp02_dc2_catalogs.DiaSource AS s"
                " WHERE s.diaObjectId = 18446744073709551617"
                " AND s.filterName = 'u'"
            )
        ],
    }


@pytest.mark.asyncio
async def test_timeseries_detail(client: AsyncClient) -> None:
    r = await client.get(
        "/api/datalink/timeseries",
        params={
            "id": 18446744073709551617,
            "table": "dp02_dc2_catalogs.ForcedSourceOnDiaObject",
            "id_column": "diaObjectId",
            "detail": "principal",
            "join_time_column": "dp02_dc2_catalogs.CcdVisit.expMidptMJD",
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT t.expMidptMJD,s.diaObjectId,s.band,s.psfFlux"
                ",s.psfFluxErr,s.psfDiffFlux,s.psfDiffFluxErr,s.ccdVisitId"
                ",s.forcedSourceOnDiaObjectId"
                " FROM dp02_dc2_catalogs.ForcedSourceOnDiaObject"
                " AS s JOIN dp02_dc2_catalogs.CcdVisit AS t"
                " ON s.ccdVisitId = t.ccdVisitId"
                " WHERE s.diaObjectId = 18446744073709551617"
            )
        ],
    }

    r = await client.get(
        "/api/datalink/timeseries",
        params={
            "id": 18446744073709551617,
            "table": "dp02_dc2_catalogs.ForcedSourceOnDiaObject",
            "id_column": "diaObjectId",
            "detail": "minimal",
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT s.diaObjectId,s.band,s.psfFlux"
                " FROM dp02_dc2_catalogs.ForcedSourceOnDiaObject AS s"
                " WHERE s.diaObjectId = 18446744073709551617"
            )
        ],
    }


@pytest.mark.asyncio
async def test_timeseries_join_style(client: AsyncClient) -> None:
    r = await client.get(
        "/api/datalink/timeseries",
        params={
            "id": 18446744073709551617,
            "table": "dp1.ForcedSource",
            "id_column": "diaObjectId",
            "detail": "principal",
            "join_time_column": "dp1.CcdVisit.expMidptMJD",
            "join_style": "ccdVisit",
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT t.expMidptMJD,s.band,s.detector,s.objectId,"
                "s.psfDiffFlux,s.psfDiffFluxErr,s.psfFlux,s.psfFluxErr,s.visit"
                " FROM dp1.ForcedSource"
                " AS s JOIN dp1.CcdVisit AS t ON s.ccdVisitId = t.ccdVisitId"
                " WHERE s.diaObjectId = 18446744073709551617"
            )
        ],
    }

    r = await client.get(
        "/api/datalink/timeseries",
        params={
            "id": 18446744073709551617,
            "table": "dp1.ForcedSource",
            "id_column": "diaObjectId",
            "detail": "principal",
            "join_time_column": "dp1.CcdVisit.expMidptMJD",
            "join_style": "visit_detector",
        },
    )
    assert r.status_code == 307
    url = urlsplit(r.headers["Location"])
    assert url.path == "/api/tap/sync"
    query = parse_qs(url.query)
    assert query == {
        "LANG": ["ADQL"],
        "REQUEST": ["doQuery"],
        "QUERY": [
            (
                "SELECT t.expMidptMJD,s.band,s.detector,s.objectId,"
                "s.psfDiffFlux,s.psfDiffFluxErr,s.psfFlux,s.psfFluxErr,s.visit"
                " FROM dp1.ForcedSource AS s JOIN dp1.CcdVisit AS t"
                " ON (s.visit = t.visitId AND s.detector = t.detector)"
                " WHERE s.diaObjectId = 18446744073709551617"
            )
        ],
    }
