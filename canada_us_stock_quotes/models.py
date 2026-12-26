"""Data models shared by every quote provider."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class Quote:
    """A single stock quote returned by a provider.

    ``price`` may be ``None`` when a provider knows the symbol but has no
    current price for it. ``market_time_utc`` is an ISO 8601 timestamp in UTC
    when the provider supplies one.
    """

    symbol: str
    price: Optional[float]
    currency: Optional[str] = None
    exchange: Optional[str] = None
    market_time_utc: Optional[str] = None
    provider: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
