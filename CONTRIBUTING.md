# Contributing

Thanks for helping improve Canada/US Stock Quotes.

## Ground rules

- **Standard library only.** Do not add runtime dependencies.
- **Data licensing matters.** New providers must use the user's own API key
  or broker account. Never embed shared credentials, never add a provider
  whose terms you have not checked, and document each provider's licensing
  limits in the README. The built-in Yahoo Finance provider is unofficial
  and personal-use only; do not present it as a licensed feed.
- **No live network in tests.** Mock network responses so the test suite
  runs offline and in CI.
- **Poll gently.** Watch mode keeps a minimum 10-second interval; do not
  lower it.

## Development

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

Try the CLI:

```bash
python3 -m canada_us_stock_quotes RY.TO AAPL
python3 -m canada_us_stock_quotes --json TSX:SHOP NASDAQ:MSFT
```

## Pull requests

- Keep each pull request focused on one change.
- Add or update tests for symbol handling, parsing, and CLI behaviour.
- Describe what changed and how you tested it.
- For a new provider, link to the provider's API and data-licensing terms.
