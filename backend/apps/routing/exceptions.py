"""Typed exceptions for external geocoding, routing, and weather providers."""


class ProviderError(Exception):
    """Base error raised when an external API call cannot be completed."""

    def __init__(self, provider: str, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.status_code = status_code


class ProviderConfigError(ProviderError):
    """Raised when a required backend API key is missing."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(provider=provider, message=message, status_code=503)


class ProviderTimeoutError(ProviderError):
    """Raised when an upstream provider request times out."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(provider=provider, message=message, status_code=504)


class ProviderUpstreamError(ProviderError):
    """Raised when an upstream provider returns an HTTP error or invalid payload."""

    def __init__(self, provider: str, message: str, status_code: int = 502) -> None:
        super().__init__(provider=provider, message=message, status_code=status_code)
