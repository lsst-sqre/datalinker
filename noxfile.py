"""nox configuration for datalinker."""

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import nox
from nox_uv import session
from testcontainers.community.redis import RedisContainer

# Default sessions.
nox.options.sessions = ["lint", "typing", "test"]

# Other nox defaults.
nox.options.default_venv_backend = "uv"
nox.options.reuse_existing_virtualenvs = True

# Redis image to use.
_REDIS_IMAGE = "redis:8"


@dataclass
class _Containers:
    """Information about the started containers."""

    env: dict[str, str]
    """Additional Gafaelfawr environment variables to set."""


@contextmanager
def _start_containers() -> Iterator[_Containers]:
    """Start the containers needed to run Alembic.

    Yields
    ------
    dict of str
        Environment variables to set when running Alembic, required to load
        the Gafaelfawr configuration.
    """
    # testcontainers is annoyingly verbose by default because nox enables
    # debug logging.
    for logger in ("docker", "redis", "testcontainers", "urllib3"):
        logging.getLogger(logger).setLevel(logging.INFO)

    # Start the containers and flesh out env with the additional required
    # Gafaelfawr settings. Ideally we wouldn't require Redis.
    redis_password = os.urandom(16).hex()
    with RedisContainer(image=_REDIS_IMAGE, password=redis_password) as redis:
        redis_host = redis.get_container_host_ip()
        redis_port = redis.get_exposed_port(redis.port)
        redis_url = f"redis://{redis_host}:{redis_port}"
        env = {
            "DATALINKER_REDIS_PASSWORD": redis_password,
            "DATALINKER_REDIS_URL": f"{redis_url}/0",
        }
        yield _Containers(env=env)


@session(name="coverage-report", uv_groups=["dev"])
def coverage_report(session: nox.Session) -> None:
    """Generate a code coverage report from the test suite."""
    session.run("coverage", "report", *session.posargs)


@session(uv_only_groups=["lint"], uv_no_install_project=True)
def lint(session: nox.Session) -> None:
    """Run pre-commit hooks."""
    session.run("prek", "run", "--all-files", *session.posargs)


@session(uv_groups=["dev"])
def test(session: nox.Session) -> None:
    """Test the Semaphore server."""
    with _start_containers() as containers:
        session.run(
            "pytest",
            "--cov=datalinker",
            "--cov-branch",
            "--cov-report=",
            *session.posargs,
            env={
                "METRICS_APPLICATION": "datalinker",
                "METRICS_ENABLED": "false",
                "METRICS_MOCK": "true",
                **containers.env,
            },
        )


@session(uv_groups=["dev", "typing"])
def typing(session: nox.Session) -> None:
    """Run mypy."""
    session.run(
        "mypy",
        *session.posargs,
        "noxfile.py",
        "src",
        "tests",
    )
