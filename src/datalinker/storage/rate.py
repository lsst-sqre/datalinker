"""Storage for rate limiting of signed download links."""

from datetime import UTC, datetime

from limits import RateLimitItemPerDay
from limits.aio.strategies import FixedWindowRateLimiter

from ..exceptions import RateLimitError
from ..models import RateLimitStatus

__all__ = [
    "RateLimitStorage",
]


class RateLimitStorage:
    """Storage for tracking dynamic rate limits.

    Currently, the only supported limit is a quota on total bytes of images
    for which datalinker returns a signed download link.

    Parameters
    ----------
    key
        Additional key for limiter, generally the type of quota.
    limiter
        Underlying fixed window rate limiter, or `None` if no rate limiting is
        being done by configuration.
    """

    def __init__(
        self, key: str, limiter: FixedWindowRateLimiter | None
    ) -> None:
        self._key = key
        self._limiter = limiter

    async def get_daily(
        self, username: str, quota: int
    ) -> RateLimitStatus | None:
        """Get information about the current status of a daily rate limit.

        Parameters
        ----------
        username
            Associated username.
        quota
            Maximum quota for that limit.

        Returns
        -------
        RateLimit or None
            Information about the status of the rate limit, or `None` if no
            limit applies.

        Raises
        ------
        RateLimitError
            Raised if there was a failure contacting the rate limiting
            backend.
        """
        if not self._limiter:
            return None
        limit = RateLimitItemPerDay(quota)
        key = (username, self._key)
        try:
            stats = await self._limiter.get_window_stats(limit, *key)
        except Exception as e:
            raise RateLimitError.from_exception(e, username) from e
        reset_at = datetime.fromtimestamp(stats.reset_time, tz=UTC)
        return RateLimitStatus(
            username=username,
            quota=quota,
            remaining=stats.remaining,
            reset_at=reset_at,
        )

    async def update_daily(self, username: str, quota: int, used: int) -> bool:
        """Update consumed units of a daily rate limit.

        Errors will be reported to Slack but not raised.

        Parameters
        ----------
        username
            Associated username.
        quota
            Maximum quota for that limit.
        used
            Amount of quota that has been used.

        Returns
        -------
        bool
            Whether the request is allowed by the user's quota.

        Raises
        ------
        RateLimitError
            Raised if there was a failure contacting the rate limiting
            backend.
        """
        if not self._limiter:
            return True
        limit = RateLimitItemPerDay(quota)
        try:
            return await self._limiter.hit(
                limit, username, self._key, cost=used
            )
        except Exception as e:
            raise RateLimitError.from_exception(e, username) from e
