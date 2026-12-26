"""Quote providers.

The package is provider-agnostic: implement :class:`QuoteProvider` with your
own licensed market-data source or broker API key and the CLI and output
formatting work unchanged.

The one built-in provider uses Yahoo Finance's public chart endpoint. That
endpoint is unofficial and is included for personal use only. It is not a
licensed data feed, must not be used to redistribute market data, and must
not be used for a public or commercial product. Real-time TSX/TSX Venture
data is licensed; use a broker or vendor feed you are entitled to use for
anything beyond personal experimentation.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from .models import Quote

_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]*$")
_EXCHANGE_PREFIXES = {
    "TSX": ".TO",
    "TSE": ".TO",
    "TSXV": ".V",
    "VENTURE": ".V",
    "NYSE": "",
    "NASDAQ": "",
    "AMEX": "",
    "US": "",
}


class ProviderError(Exception):
    """Raised when a provider cannot return a quote for a symbol."""


def normalize_symbol(raw: str) -> str:
    """Normalize a user-supplied symbol.

    Accepted forms include plain US symbols (``AAPL``), Yahoo-style Canadian
    symbols (``RY.TO`` for TSX, ``ABC.V`` for TSX Venture), and exchange
    prefixes (``TSX:RY``, ``TSXV:ABC``, ``NASDAQ:AAPL``).
    """

    if not isinstance(raw, str):
        raise ProviderError(f"Invalid symbol: {raw!r}")

    symbol = raw.strip().upper()
    if ":" in symbol:
        prefix, _, rest = symbol.partition(":")
        if prefix not in _EXCHANGE_PREFIXES or not rest:
            raise ProviderError(f"Invalid symbol: {raw!r}")
        suffix = _EXCHANGE_PREFIXES[prefix]
        symbol = rest if not suffix or rest.endswith(suffix) else f"{rest}{suffix}"

    if not _SYMBOL_RE.match(symbol):
        raise ProviderError(f"Invalid symbol: {raw!r}")
    return symbol


def market_for_symbol(symbol: str) -> str:
    """Return a plain-language market label for a normalized symbol."""

    normalized = normalize_symbol(symbol)
    if normalized.endswith(".TO"):
        return "TSX (Canada)"
    if normalized.endswith(".V"):
        return "TSX Venture (Canada)"
    return "US"


class QuoteProvider(ABC):
    """Interface every quote provider implements.

    Subclasses should raise :class:`ProviderError` with a user-readable
    message when a quote cannot be retrieved, rather than leaking raw
    network or parsing exceptions to the CLI.
    """

    name = "custom"

    @abstractmethod
    def fetch_quote(self, symbol: str) -> Quote:
        """Return a quote for ``symbol`` or raise :class:`ProviderError`."""
        raise NotImplementedError


class YahooFinanceProvider(QuoteProvider):
    """Unofficial Yahoo Finance provider for personal use only.

    No API key is required, but this is not an official or licensed feed.
    Poll gently (the CLI enforces a minimum 10-second watch interval), do
    not redistribute the data, and do not build a public or commercial
    scanner on it.
    """

    name = "yahoo"
    _BASE_URL = "https://query1.finance.yahoo.com/v8/finance/chart/"

    def __init__(
        self,
        timeout: float = 15.0,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.timeout = timeout
        # Injectable for tests so no live network is needed.
        self._opener = opener or urllib.request.urlopen

    def _fetch_payload(self, symbol: str) -> dict[str, Any]:
        encoded = urllib.parse.quote(symbol, safe="")
        url = (
            f"{self._BASE_URL}{encoded}"
            "?interval=1m&range=1d&includePrePost=false"
        )
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (personal market-data sample)"},
        )
        try:
            with self._opener(request, timeout=self.timeout) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as exc:
            raise ProviderError(f"Yahoo Finance returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProviderError(f"Could not reach Yahoo Finance: {exc}") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ProviderError("Yahoo Finance returned unreadable data") from exc

        if not isinstance(payload, dict):
            raise ProviderError("Yahoo Finance returned unexpected data")
        return payload

    @staticmethod
    def parse_payload(symbol: str, payload: dict[str, Any]) -> Quote:
        """Parse a Yahoo chart payload into a :class:`Quote`."""

        try:
            chart = payload["chart"]
            error = chart.get("error")
            if error:
                description = (
                    error.get("description") if isinstance(error, dict) else str(error)
                )
                raise ProviderError(description or f"No data for {symbol}")
            result = chart["result"][0]
            meta = result["meta"]
        except ProviderError:
            raise
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ProviderError(f"No quote data returned for {symbol}") from exc

        price = meta.get("regularMarketPrice")
        market_time = meta.get("regularMarketTime")
        return Quote(
            symbol=symbol,
            price=float(price) if isinstance(price, (int, float)) else None,
            currency=meta.get("currency"),
            exchange=meta.get("exchangeName"),
            market_time_utc=(
                datetime.fromtimestamp(market_time, timezone.utc).isoformat()
                if isinstance(market_time, (int, float))
                else None
            ),
            provider=YahooFinanceProvider.name,
        )

    def fetch_quote(self, symbol: str) -> Quote:
        normalized = normalize_symbol(symbol)
        return self.parse_payload(normalized, self._fetch_payload(normalized))


def get_provider(name: str, timeout: float = 15.0) -> QuoteProvider:
    """Return a built-in provider by name."""

    if name == YahooFinanceProvider.name:
        return YahooFinanceProvider(timeout=timeout)
    raise ProviderError(
        f"Unknown provider {name!r}. Built-in providers: yahoo. "
        "Implement QuoteProvider to use your own licensed data source."
    )
