class ProviderError(Exception):
    """Base for provider failures; `code` becomes the API error code."""

    code = "provider_unavailable"
    status = 502

    def __init__(self, message: str = "The search provider did not respond."):
        super().__init__(message)


class ProviderRateLimited(ProviderError):
    code = "provider_rate_limited"
    status = 503


class BudgetExhausted(ProviderError):
    code = "budget_exhausted"
    status = 429
