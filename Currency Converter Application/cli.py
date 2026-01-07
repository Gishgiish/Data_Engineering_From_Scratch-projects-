import argparse
from decimal import Decimal
from currency import parse_amount, convert, format_amount, CurrencyError


def main():
    parser = argparse.ArgumentParser(description='Convert between world currencies using real-time rates')
    parser.add_argument('amount', help='Amount to convert (string; respects locale rules if --input-locale provided)')
    parser.add_argument('from_currency', help='Source currency (ISO 4217 code, e.g. USD)')
    parser.add_argument('to_currency', help='Target currency (ISO 4217 code, e.g. EUR)')
    parser.add_argument('--input-locale', help='Locale for parsing the input amount (e.g. en_US, de_DE)')
    parser.add_argument('--output-locale', help='Locale for formatting the output amount (e.g. en_US, fr_FR)')
    parser.add_argument('--raw', action='store_true', help='Print raw numeric result without currency formatting')
    args = parser.parse_args()

    try:
        amt = parse_amount(args.amount, locale=args.input_locale)
    except CurrencyError as e:
        print('Error parsing amount:', e)
        raise SystemExit(2)

    try:
        res = convert(amt, args.from_currency, args.to_currency)
    except CurrencyError as e:
        print('Conversion error:', e)
        raise SystemExit(3)

    converted = res['result']
    rate = res['rate']

    if args.raw:
        print(f"{converted}")
        return

    out = format_amount(converted, args.to_currency, locale=args.output_locale)
    print(out)
    print(f"Rate: 1 {args.from_currency.upper()} = {rate} {args.to_currency.upper()}")


if __name__ == '__main__':
    main()
