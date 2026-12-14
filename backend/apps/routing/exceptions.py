"""Typed exceptions for external geocoding, routing, and weather providers."""


class ProviderError(Exception):
    """Base error raised when an external API call cannot be completed."""

    def __init__(
        self,
        provider: str,
        message: str,
        status_code: int = 502,
        error_code: str = "PROVIDER_ERROR",
        fallback_note: str | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.fallback_note = fallback_note


class ProviderConfigError(ProviderError):
    """Raised when a required backend API key is missing."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(
            provider=provider,
            message=message,
            status_code=503,
            error_code="PROVIDER_NOT_CONFIGURED",
        )


class ProviderTimeoutError(ProviderError):
    """Raised when an upstream provider request times out."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(
            provider=provider,
            message=message,
            status_code=504,
            error_code="UPSTREAM_TIMEOUT",
        )


class ProviderUpstreamError(ProviderError):
    """Raised when an upstream provider returns an HTTP error or invalid payload."""

    def __init__(
        self,
        provider: str,
        message: str,
        status_code: int = 502,
        error_code: str = "UPSTREAM_SERVICE_ERROR",
    ) -> None:
        super().__init__(
            provider=provider,
            message=message,
            status_code=status_code,
            error_code=error_code,
        )


class RouteNotFoundError(ProviderError):
    """Raised when locations cannot be connected by a valid routable truck network."""

    def __init__(
        self,
        provider: str,
        message: str,
        error_code: str = "NO_ROUTE_FOUND",
        status_code: int = 422,
        fallback_note: str | None = None,
    ) -> None:
        super().__init__(
            provider=provider,
            message=message,
            status_code=status_code,
            error_code=error_code,
            fallback_note=fallback_note,
        )
