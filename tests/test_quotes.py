"""Unit tests. All network access is mocked; nothing here hits the internet."""

import io
import json
import unittest
import urllib.error
from unittest.mock import MagicMock

from canada_us_stock_quotes.cli import fetch_all, format_table, main, run_once
from canada_us_stock_quotes.models import Quote
from canada_us_stock_quotes.providers import (
    ProviderError,
    QuoteProvider,
    YahooFinanceProvider,
    get_provider,
    market_for_symbol,
    normalize_symbol,
)

YAHOO_PAYLOAD = {
    "chart": {
        "result": [
            {
                "meta": {
                    "regularMarketPrice": 262.39,
                    "currency": "CAD",
                    "exchangeName": "TOR",
                    "regularMarketTime": 1798156800,
                }
            }
        ],
        "error": None,
    }
}


class FakeProvider(QuoteProvider):
    name = "fake"

    def fetch_quote(self, symbol):
        if symbol == "BAD":
            raise ProviderError("No data for BAD")
        return Quote(
            symbol=symbol,
            price=100.0,
            currency="CAD" if symbol.endswith((".TO", ".V")) else "USD",
            exchange="TOR" if symbol.endswith(".TO") else "NMS",
            market_time_utc="2026-12-24T18:00:00+00:00",
            provider=self.name,
        )


class SymbolTests(unittest.TestCase):
    def test_normalizes_us_and_canadian_symbols(self):
        self.assertEqual(normalize_symbol(" aapl "), "AAPL")
        self.assertEqual(normalize_symbol("ry.to"), "RY.TO")
        self.assertEqual(normalize_symbol("abc.v"), "ABC.V")

    def test_exchange_prefixes(self):
        self.assertEqual(normalize_symbol("TSX:RY"), "RY.TO")
        self.assertEqual(normalize_symbol("TSXV:ABC"), "ABC.V")
        self.assertEqual(normalize_symbol("NASDAQ:AAPL"), "AAPL")
        self.assertEqual(normalize_symbol("TSX:RY.TO"), "RY.TO")

    def test_rejects_invalid_symbols(self):
        for raw in ["", "RY TO", "TSX:", "LSE:VOD", "RY;DROP"]:
            with self.assertRaises(ProviderError):
                normalize_symbol(raw)

    def test_market_labels(self):
        self.assertEqual(market_for_symbol("RY.TO"), "TSX (Canada)")
        self.assertEqual(market_for_symbol("ABC.V"), "TSX Venture (Canada)")
        self.assertEqual(market_for_symbol("AAPL"), "US")


class YahooProviderTests(unittest.TestCase):
    def test_parse_payload(self):
        quote = YahooFinanceProvider.parse_payload("RY.TO", YAHOO_PAYLOAD)
        self.assertEqual(quote.symbol, "RY.TO")
        self.assertEqual(quote.price, 262.39)
        self.assertEqual(quote.currency, "CAD")
        self.assertEqual(quote.exchange, "TOR")
        self.assertTrue(quote.market_time_utc.endswith("+00:00"))
        self.assertEqual(quote.provider, "yahoo")

    def test_parse_payload_error(self):
        payload = {"chart": {"result": None, "error": {"description": "Not found"}}}
        with self.assertRaisesRegex(ProviderError, "Not found"):
            YahooFinanceProvider.parse_payload("NOPE", payload)

    def test_parse_payload_missing_result(self):
        with self.assertRaises(ProviderError):
            YahooFinanceProvider.parse_payload("RY.TO", {"chart": {"result": []}})

    def test_fetch_quote_with_mocked_network(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            YAHOO_PAYLOAD
        ).encode()
        # json.load reads from the response object; give it a real stream.
        response.__enter__.return_value = io.BytesIO(
            json.dumps(YAHOO_PAYLOAD).encode()
        )
        opener = MagicMock(return_value=response)

        provider = YahooFinanceProvider(opener=opener)
        quote = provider.fetch_quote("tsX:ry")

        self.assertEqual(quote.symbol, "RY.TO")
        self.assertEqual(quote.price, 262.39)
        request = opener.call_args.args[0]
        self.assertIn("RY.TO", request.full_url)

    def test_fetch_quote_network_error_is_graceful(self):
        opener = MagicMock(side_effect=urllib.error.URLError("offline"))
        provider = YahooFinanceProvider(opener=opener)
        with self.assertRaisesRegex(ProviderError, "Could not reach"):
            provider.fetch_quote("AAPL")

    def test_fetch_quote_http_error_is_graceful(self):
        opener = MagicMock(
            side_effect=urllib.error.HTTPError("url", 429, "Too Many", None, None)
        )
        provider = YahooFinanceProvider(opener=opener)
        with self.assertRaisesRegex(ProviderError, "HTTP 429"):
            provider.fetch_quote("AAPL")

    def test_unknown_provider(self):
        with self.assertRaises(ProviderError):
            get_provider("nope")


class CliTests(unittest.TestCase):
    def test_fetch_all_captures_per_symbol_errors(self):
        rows = fetch_all(FakeProvider(), ["RY.TO", "BAD", "not a symbol"])
        self.assertEqual(rows[0]["price"], 100.0)
        self.assertIn("error", rows[1])
        self.assertIn("error", rows[2])

    def test_format_table(self):
        text = format_table(fetch_all(FakeProvider(), ["AAPL", "BAD"]))
        self.assertIn("AAPL", text)
        self.assertIn("100.00", text)
        self.assertIn("ERROR", text)

    def test_run_once_json_output(self):
        out = io.StringIO()
        code = run_once(FakeProvider(), ["RY.TO", "AAPL"], as_json=True, out=out)
        self.assertEqual(code, 0)
        rows = json.loads(out.getvalue())
        self.assertEqual([row["symbol"] for row in rows], ["RY.TO", "AAPL"])

    def test_run_once_all_failures_exit_nonzero(self):
        out = io.StringIO()
        code = run_once(FakeProvider(), ["BAD"], out=out)
        self.assertEqual(code, 1)

    def test_main_watch_enforces_minimum_interval(self):
        with self.assertRaises(SystemExit):
            main(["AAPL", "--watch", "5"], provider=FakeProvider(), out=io.StringIO())

    def test_main_watch_mode_sleeps_at_least_ten_seconds(self):
        sleeps = []
        out = io.StringIO()
        code = main(
            ["AAPL", "--watch", "10"],
            provider=FakeProvider(),
            out=out,
            sleep=sleeps.append,
            max_iterations=3,
        )
        self.assertEqual(code, 0)
        self.assertEqual(sleeps, [10, 10])
        self.assertEqual(out.getvalue().count("AAPL"), 3)

    def test_main_json_flag(self):
        out = io.StringIO()
        code = main(["SHOP.TO", "--json"], provider=FakeProvider(), out=out)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())[0]["currency"], "CAD")


if __name__ == "__main__":
    unittest.main()
