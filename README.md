# Canada/US Stock Quotes

A small, provider-agnostic command-line tool for fetching Canadian (TSX and
TSX Venture) and US stock quotes. It uses only the Python standard library —
no dependencies to install.

> **Data-licensing caveat, read this first:** the built-in provider uses
> Yahoo Finance's public chart endpoint. That endpoint is **unofficial** and
> is included for **personal use only**. It is not a licensed market-data
> feed. Do not redistribute the data, and do not build a public or
> commercial product or scanner on it. Real-time TSX/TSX Venture data is
> licensed by the exchange; free public APIs generally provide US data live
> but Canadian data delayed or end-of-day. For anything beyond personal
> experimentation, plug in a broker or vendor feed you are entitled to use
> (see [Bring your own provider](#bring-your-own-provider)).

## Quick start

```bash
git clone https://github.com/Nigil1121/canada-us-stock-quotes.git
cd canada-us-stock-quotes
python3 -m canada_us_stock_quotes RY.TO SHOP.TO ENB.TO AAPL MSFT
```

Example output:

```text
RY.TO         262.39 CAD  TOR  2026-12-24T18:00:00+00:00
SHOP.TO       257.88 CAD  TOR  2026-12-24T18:00:00+00:00
AAPL          345.67 USD  NMS  2026-12-24T18:00:01+00:00
```

(Prices above are illustrative. When markets are closed you will see the
last session's prices.)

Or install it as a command:

```bash
pip install .
canada-us-stock-quotes RY.TO AAPL
```

## Symbols

| Market | Form | Examples |
| --- | --- | --- |
| TSX (Canada) | `SYMBOL.TO` or `TSX:SYMBOL` | `RY.TO`, `TSX:SHOP` |
| TSX Venture (Canada) | `SYMBOL.V` or `TSXV:SYMBOL` | `ABC.V`, `TSXV:ABC` |
| US | plain symbol | `AAPL`, `MSFT`, `NVDA` |

With no symbols, the tool fetches `RY.TO SHOP.TO ENB.TO AAPL MSFT`.

## Options

```bash
# JSON output, for scripts
python3 -m canada_us_stock_quotes --json RY.TO AAPL

# Watch mode: repeat every 30 seconds (minimum interval is 10 seconds)
python3 -m canada_us_stock_quotes --watch 30 RY.TO SHOP.TO AAPL

# Network timeout
python3 -m canada_us_stock_quotes --timeout 5 AAPL
```

Watch mode refuses intervals under 10 seconds. Polling faster than that is
unnecessary for quotes and can get you rate-limited by the data source.

Errors are reported per symbol, so one bad ticker does not stop the rest.
The exit code is `0` when at least one quote succeeds and `1` when every
symbol fails.

## Bring your own provider

The design is provider-agnostic so you can use a data source you are
licensed for — for example your broker's API with your own API key, or a
market-data vendor. Implement the `QuoteProvider` interface and return
`Quote` objects:

```python
import os
from canada_us_stock_quotes import ProviderError, Quote, QuoteProvider
from canada_us_stock_quotes.cli import main


class MyBrokerProvider(QuoteProvider):
    name = "my-broker"

    def __init__(self):
        self.api_key = os.environ["MY_BROKER_API_KEY"]

    def fetch_quote(self, symbol):
        # Call your licensed data source here, using your own key.
        # Raise ProviderError("...") with a readable message on failure.
        ...
        return Quote(
            symbol=symbol,
            price=123.45,
            currency="CAD",
            exchange="TSX",
            market_time_utc="2026-12-24T18:00:00+00:00",
            provider=self.name,
        )


raise SystemExit(main(provider=MyBrokerProvider()))
```

Notes for provider authors:

- Normalize symbols with `normalize_symbol()` if your source uses different
  conventions, and map them inside your provider.
- Never commit API keys. Read them from environment variables.
- Respect your data licence: many feeds allow personal display but not
  redistribution, and Canadian real-time data is licensed separately.
- If you contribute a provider upstream, it must work with the user's own
  key/account and must not embed shared credentials.

## Development

Run the tests (standard-library `unittest`, all network access mocked):

```bash
python3 -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) first — especially the data-licensing
rules for new providers.

## Licence

MIT. See [LICENSE](LICENSE). The licence covers this code only; it does not
grant any rights to market data returned by any provider.
