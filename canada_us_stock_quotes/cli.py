"""Command-line interface for Canada/US stock quotes."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Callable, Iterable, Optional, TextIO

from .models import Quote
from .providers import ProviderError, QuoteProvider, get_provider, normalize_symbol

DEFAULT_SYMBOLS = ["RY.TO", "SHOP.TO", "ENB.TO", "AAPL", "MSFT"]
MIN_WATCH_SECONDS = 10


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="canada-us-stock-quotes",
        description=(
            "Fetch Canada (TSX/TSX Venture) and US stock quotes. "
            "Canadian symbols use .TO/.V suffixes or TSX:/TSXV: prefixes; "
            "US symbols are plain, e.g. AAPL."
        ),
    )
    parser.add_argument(
        "symbols",
        nargs="*",
        default=DEFAULT_SYMBOLS,
        help="Symbols to fetch (default: %(default)s)",
    )
    parser.add_argument(
        "--provider",
        default="yahoo",
        help=(
            "Quote provider (default: yahoo, an unofficial personal-use "
            "provider; see README for data-licensing caveats)"
        ),
    )
    parser.add_argument(
        "--watch",
        type=int,
        default=0,
        metavar="SECONDS",
        help=f"Repeat every SECONDS (minimum {MIN_WATCH_SECONDS}); 0 runs once",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print quotes as JSON instead of a table",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Network timeout in seconds (default: %(default)s)",
    )
    return parser


def fetch_all(
    provider: QuoteProvider, symbols: Iterable[str]
) -> list[dict]:
    """Fetch every symbol, capturing per-symbol errors instead of failing."""

    rows: list[dict] = []
    for raw in symbols:
        try:
            symbol = normalize_symbol(raw)
        except ProviderError as exc:
            rows.append({"symbol": str(raw), "error": str(exc)})
            continue
        try:
            rows.append(provider.fetch_quote(symbol).to_dict())
        except ProviderError as exc:
            rows.append({"symbol": symbol, "error": str(exc)})
        except Exception as exc:  # A custom provider should not crash the CLI.
            rows.append({"symbol": symbol, "error": f"Provider error: {exc}"})
    return rows


def format_table(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        if "error" in row:
            lines.append(f"{row['symbol']:10} ERROR: {row['error']}")
            continue
        price = row.get("price")
        price_text = f"{price:>10.2f}" if isinstance(price, (int, float)) else f"{'—':>10}"
        lines.append(
            f"{row['symbol']:10} {price_text} "
            f"{row.get('currency') or ''}  {row.get('exchange') or ''}  "
            f"{row.get('market_time_utc') or ''}".rstrip()
        )
    return "\n".join(lines)


def run_once(
    provider: QuoteProvider,
    symbols: Iterable[str],
    as_json: bool = False,
    out: Optional[TextIO] = None,
) -> int:
    """Fetch and print one round of quotes. Returns a process exit code."""

    stream = out if out is not None else sys.stdout
    rows = fetch_all(provider, symbols)
    if as_json:
        print(json.dumps(rows, indent=2), file=stream)
    else:
        print(format_table(rows), file=stream)
    return 0 if any("error" not in row for row in rows) else 1


def main(
    argv: Optional[list[str]] = None,
    provider: Optional[QuoteProvider] = None,
    out: Optional[TextIO] = None,
    sleep: Callable[[float], None] = time.sleep,
    max_iterations: Optional[int] = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.watch != 0 and args.watch < MIN_WATCH_SECONDS:
        parser.error(
            f"--watch must be 0 (run once) or at least {MIN_WATCH_SECONDS} seconds; "
            "polling faster can get you rate-limited and is not needed for quotes"
        )
    if args.timeout <= 0:
        parser.error("--timeout must be greater than 0")

    if provider is None:
        try:
            provider = get_provider(args.provider, timeout=args.timeout)
        except ProviderError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    stream = out if out is not None else sys.stdout
    iteration = 0
    exit_code = 1
    while True:
        iteration += 1
        exit_code = run_once(provider, args.symbols, as_json=args.json, out=stream)
        if args.watch <= 0:
            break
        if max_iterations is not None and iteration >= max_iterations:
            break
        sleep(max(args.watch, MIN_WATCH_SECONDS))
        if not args.json:
            print("---", file=stream, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
