"""Component factory for datalinker."""

from dataclasses import dataclass
from typing import Self

from httpx2 import AsyncClient
from limits.aio.strategies import FixedWindowRateLimiter
from limits.storage import storage_from_string
from lsst.daf.butler import LabeledButlerFactoryProtocol
from redis.asyncio import BlockingConnectionPool
from redis.asyncio.retry import Retry
from redis.backoff import ExponentialBackoff
from rubin.repertoire import DiscoveryClient
from safir.slack.webhook import SlackWebhookClient
from structlog.stdlib import BoundLogger

from .config import Config, config
from .constants import (
    REDIS_BACKOFF_MAX,
    REDIS_BACKOFF_START,
    REDIS_POOL_SIZE,
    REDIS_POOL_TIMEOUT,
    REDIS_RETRIES,
    REDIS_TIMEOUT,
)
from .services.links import LinksService
from .storage.gafaelfawr import GafaelfawrStorage
from .storage.rate import RateLimitStorage

__all__ = ["Factory"]


@dataclass(frozen=True, slots=True)
class ProcessContext:
    """Per-process application context.

    This object caches all of the per-process singletons that can be reused
    for every request and only need to be recreated if the application
    configuration changes.
    """

    rate_limiter: FixedWindowRateLimiter
    """Underlying rate limit storage."""

    @classmethod
    def from_config(cls, config: Config) -> Self:
        """Create a new process context from the datalinker configuration.

        Parameters
        ----------
        config
            The datalinker configuration.

        Returns
        -------
        ProcessContext
            Shared context for a datalinker process.
        """
        backoff = ExponentialBackoff(
            base=REDIS_BACKOFF_START, cap=REDIS_BACKOFF_MAX
        )
        redis_pool = BlockingConnectionPool.from_url(
            str(config.redis_url),
            password=config.redis_password.get_secret_value(),
            max_connections=REDIS_POOL_SIZE,
            retry=Retry(backoff, REDIS_RETRIES),
            retry_on_timeout=True,
            socket_keepalive=True,
            socket_timeout=REDIS_TIMEOUT,
            timeout=REDIS_POOL_TIMEOUT,
        )
        rate_limiter_storage = storage_from_string(
            "async+redis://",
            implementation="redispy",
            connection_pool=redis_pool,  # type: ignore[arg-type]
        )

        return cls(rate_limiter=FixedWindowRateLimiter(rate_limiter_storage))


class Factory:
    """Component factory for datalinker.

    Parameters
    ----------
    context
        Shared process context.
    http_client
        Shared HTTP client.
    butler_factory
        Shared labeled Butler factory.
    discovery_client
        Service discovery client.
    logger
        Logger to use.
    """

    def __init__(
        self,
        *,
        context: ProcessContext,
        butler_factory: LabeledButlerFactoryProtocol,
        http_client: AsyncClient,
        discovery_client: DiscoveryClient,
        logger: BoundLogger,
    ) -> None:
        self._context = context
        self._butler_factory = butler_factory
        self._http_client = http_client
        self._discovery = discovery_client
        self._logger = logger

    def create_links_service(self) -> LinksService:
        """Create a service for generating the DataLink response."""
        slack_client = self.create_slack_client()
        return LinksService(
            butler_factory=self._butler_factory,
            rate_limit_storage=RateLimitStorage(
                "image_size", self._context.rate_limiter
            ),
            gafaelfawr_storage=GafaelfawrStorage(
                http_client=self._http_client,
                discovery_client=self._discovery,
                slack_client=slack_client,
                logger=self._logger,
            ),
            discovery_client=self._discovery,
            slack_client=slack_client,
            logger=self._logger,
        )

    def create_slack_client(self) -> SlackWebhookClient | None:
        """Create a client for sending messages to Slack.

        Returns
        -------
        safir.slack.webhook.SlackWebhookClient or None
            Configured Slack client if a Slack webhook was configured,
            otherwise `None`.
        """
        if not config.slack_webhook:
            return None
        return SlackWebhookClient(
            config.slack_webhook.get_secret_value(),
            "datalinker",
            self._logger,
        )
