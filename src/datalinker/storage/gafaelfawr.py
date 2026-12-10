"""Client for Gafaelfawr user information."""

from httpx2 import AsyncClient
from rubin.gafaelfawr import (
    GafaelfawrClient,
    GafaelfawrDownloadQuota,
    GafaelfawrError,
    GafaelfawrNotFoundError,
)
from rubin.repertoire import DiscoveryClient
from safir.sentry import report_exception
from safir.slack.webhook import SlackWebhookClient
from structlog.stdlib import BoundLogger

__all__ = ["GafaelfawrStorage"]


class GafaelfawrStorage:
    """Get quota information from Gafaelfawr.

    Parameters
    ----------
    http_client
        Shared HTTP client.
    discovery_client
        Shared service discovery client.
    slack_client
        Client to send errors to Slack.
    logger
        Logger for messages.
    """

    def __init__(
        self,
        *,
        http_client: AsyncClient,
        discovery_client: DiscoveryClient,
        slack_client: SlackWebhookClient | None,
        logger: BoundLogger,
    ) -> None:
        self._slack = slack_client
        self._logger = logger
        self._gafaelfawr = GafaelfawrClient(
            http_client, discovery_client=discovery_client
        )

    async def get_user_quota(
        self, token: str
    ) -> GafaelfawrDownloadQuota | None:
        """Get quota information for a user, with caching.

        Parameters
        ----------
        token
            Delegated token for that user.

        Returns
        -------
        GafaelfawrDownloadQuota or None
            Quota information for the user, or `None` if the user has no
            download quota or if there was any problem talking to Gafaelfawr.
        """
        try:
            info = await self._gafaelfawr.get_user_info(token)
        except GafaelfawrNotFoundError:
            return None
        except GafaelfawrError as e:
            await report_exception(e, slack_client=self._slack)
            msg = "Cannot contact Gafaelfawr for quota information"
            self._logger.exception(msg)
            return None
        if not info.quota or not info.quota.download:
            return None
        return info.quota.download
