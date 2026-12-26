"""Canada/US stock quotes with a provider-agnostic design."""

from .models import Quote
from .providers import (
    ProviderError,
    QuoteProvider,
    YahooFinanceProvider,
    get_provider,
    market_for_symbol,
    normalize_symbol,
)

__all__ = [
    "ProviderError",
    "Quote",
    "QuoteProvider",
    "YahooFinanceProvider",
    "get_provider",
    "market_for_symbol",
    "normalize_symbol",
]

__version__ = "1.0.0"
