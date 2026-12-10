"""Per-request context."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from httpx2 import AsyncClient
from lsst.daf.butler import LabeledButlerFactory
from rubin.repertoire import DiscoveryClient, discovery_dependency
from safir.dependencies.gafaelfawr import (
    auth_delegated_token_dependency,
    auth_logger_dependency,
)
from safir.dependencies.http_client import http_client_dependency
from safir.metrics import EventManager
from structlog.stdlib import BoundLogger

from ..config import config
from ..events import Events
from ..factory import Factory, ProcessContext

__all__ = [
    "ContextDependency",
    "RequestContext",
    "context_dependency",
]


@dataclass(slots=True)
class RequestContext:
    """Holds per-request context, such as the factory."""

    request: Request
    """Incoming request."""

    token: str
    """Delegated token associated with the request."""

    factory: Factory
    """Component factory."""

    logger: BoundLogger
    """Per-request logger."""

    events: Events
    """Events publishers."""


class ContextDependency:
    """Provide a per-request context as a FastAPI dependency.

    Holds shared global state that is used for every request and uses it to
    create a new factory and request context for each request.
    """

    def __init__(self) -> None:
        self._repositories: dict[str, str] = {}
        self._butler_factory: LabeledButlerFactory | None = None
        self._events: Events | None = None
        self._process_context: ProcessContext | None = None

    async def initialize(self, event_manager: EventManager) -> None:
        """Initialize the process-wide shared context.

        Parameters
        ----------
        event_manager
            Global event manager.
        """
        self._events = Events()
        await self._events.initialize(event_manager)
        self._process_context = ProcessContext.from_config(config)

    async def __call__(
        self,
        *,
        request: Request,
        http_client: Annotated[AsyncClient, Depends(http_client_dependency)],
        discovery: Annotated[DiscoveryClient, Depends(discovery_dependency)],
        token: Annotated[str, Depends(auth_delegated_token_dependency)],
        logger: Annotated[BoundLogger, Depends(auth_logger_dependency)],
    ) -> RequestContext:
        if not self._events or not self._process_context:
            raise RuntimeError("Context dependency not initialized")
        repositories = await discovery.butler_repositories()
        if not self._butler_factory or repositories != self._repositories:
            self._butler_factory = LabeledButlerFactory(repositories)
            self._repositories = repositories
        bound_factory = self._butler_factory.bind(access_token=token)
        factory = Factory(
            context=self._process_context,
            http_client=http_client,
            butler_factory=bound_factory,
            discovery_client=discovery,
            logger=logger,
        )
        return RequestContext(
            request=request,
            token=token,
            factory=factory,
            logger=logger,
            events=self._events,
        )


context_dependency = ContextDependency()
"""The dependency that will return the per-request context."""
