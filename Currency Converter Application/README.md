# Currency Converter CLI

Simple CLI that converts between 50+ world currencies using real-time rates from exchangerate.host.

Installation

1. Create a virtualenv and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

Usage

Basic conversion:

```bash
python cli.py 100 USD EUR
```

Using locale-aware input and output formatting:

```bash
python cli.py "1.234,56" EUR USD --input-locale de_DE --output-locale en_US
```

Options

- `--input-locale`: locale used to parse the input amount (e.g. `de_DE`, `en_US`).
- `--output-locale`: locale used to format the output amount.
- `--raw`: print raw numeric result without currency formatting.

Error handling

- Network errors and API failures will exit with non-zero status and print an error.
- Invalid input amounts will be reported with a helpful message.

Notes

- Rounding follows currency minor unit rules (e.g., JPY has 0 decimals, some currencies use 3).
- The tool uses exchangerate.host and needs internet access.
