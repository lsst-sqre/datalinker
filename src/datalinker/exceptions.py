"""Exceptions for datalinker."""

from datetime import datetime
from typing import Self

import humanize
from fastapi import status
from safir.fastapi import ClientRequestError
from safir.models import ErrorLocation
from safir.slack.blockkit import SlackException

from .models import RateLimitStatus

__all__ = [
    "ButlerError",
    "ButlerUriNotSignedError",
    "IdentifierError",
    "IdentifierMalformedError",
    "IdentifierNotFoundError",
    "QuotaExceededError",
    "RateLimitError",
]


class ButlerError(Exception):
    """Error in parsing the results of a Butler call."""


class ButlerUriNotSignedError(ButlerError):
    """An image URL returned from the Butler was not signed."""

    def __init__(self, url: str) -> None:
        super().__init__(f"Image URL {url} from Butler server was not signed")


class IdentifierError(ClientRequestError):
    """Invalid identifier."""


class IdentifierMalformedError(IdentifierError):
    """An identifier could not be parsed."""

    error = "malformed_ivoid"

    def __init__(self, id: str) -> None:
        super().__init__(f"Unable to extract valid dataset ID from '{id}'")


class IdentifierNotFoundError(IdentifierError):
    """No dataset found for this identifier."""

    error = "ivoid_not_found"
    status_code = status.HTTP_404_NOT_FOUND

    def __init__(
        self,
        id: str,
        location: ErrorLocation | None = None,
        field_path: list[str] | None = None,
    ) -> None:
        super().__init__(f"Unknown dataset ID '{id}'", location, field_path)


class QuotaExceededError(ClientRequestError):
    """Results would exceed the user's download bytes quota."""

    error = "quota_exceeded"
    status_code = status.HTTP_429_TOO_MANY_REQUESTS

    def __init__(self, username: str, quota: int, reset_at: datetime) -> None:
        quota_human = humanize.naturalsize(quota, binary=True)
        msg = f"Daily download quota ({quota_human}) exceeded"
        super().__init__(msg)
        self.username = username
        self.quota = quota
        self.reset_at = reset_at

    @classmethod
    def from_rate_limit_status(cls, status: RateLimitStatus) -> Self:
        """Create an exception from rate limit metadata.

        Parameters
        ----------
        username
            Username of user who exceeded their quota.
        status
            Quota information.
        """
        return cls(status.username, status.quota, status.reset_at)


class RateLimitError(SlackException):
    """Error checking the user's rate limit."""

    @classmethod
    def from_exception(cls, exc: Exception, user: str | None = None) -> Self:
        """Create an exception from an underlying rate limit exception.

        Parameters
        ----------
        exc
            Exception raised by the rate limit library.
        user
            Username associated with the exception.
        """
        if str(exc):
            return cls(f"{type(exc).__name__}: {exc!s}", user)
        else:
            return cls(str(exc), user)
