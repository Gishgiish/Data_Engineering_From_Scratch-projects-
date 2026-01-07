from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from babel.numbers import parse_decimal, format_currency
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Minor units (decimal digits) for many currencies. Fallback to 2 if missing.
MINOR_UNITS = {
    'USD': 2, 'EUR': 2, 'GBP': 2, 'JPY': 0, 'CNY': 2, 'INR': 2, 'AUD': 2,
    'CAD': 2, 'CHF': 2, 'SEK': 2, 'NOK': 2, 'DKK': 2, 'NZD': 2, 'ZAR': 2,
    'BRL': 2, 'MXN': 2, 'SGD': 2, 'HKD': 2, 'KRW': 0, 'RUB': 2, 'TRY': 2,
    'PLN': 2, 'CZK': 2, 'HUF': 2, 'ILS': 2, 'SAR': 2, 'AED': 2, 'MYR': 2,
    'THB': 2, 'IDR': 2, 'PHP': 2, 'TWD': 2, 'VND': 0, 'KWD': 3, 'BHD': 3,
    'OMR': 3, 'JOD': 3, 'LBP': 2, 'EGP': 2, 'NGN': 2, 'KES': 2, 'UGX': 0,
    'TZS': 2, 'RWF': 0, 'MAD': 2, 'DZD': 2, 'ARS': 2, 'CLP': 0, 'COP': 2,
    'PYG': 0, 'UYU': 2, 'ISK': 0
}

API_BASE = "https://api.exchangerate.host"

# Custom Exception
class CurrencyError(Exception):
    pass

# Network Session SetUp with Retries
def _requests_session(retries=3, backoff=0.3, status_forcelist=(500, 502, 504)):
    # 1. Create a session instance
    s = requests.Session()
    
    # 2. Define a Retry strategy, exponetial backoff and status codes to retry on(server side errors)
    retry = Retry(total=retries, backoff_factor=backoff, status_forcelist=status_forcelist)
    
    # 3. Create an HTTPAdapter with the retry strategy
    adapter = HTTPAdapter(max_retries=retry)
    
    # 4. Mount the adapter to both http and https protocols
    s.mount('https://', adapter)
    s.mount('http://', adapter)
    
    # 5. Return the session
    return s


def parse_amount(amount_str: str, locale: str | None = None) -> Decimal:
    """Parse an amount string using `locale` decimal rules. If locale is None,
    it will attempt Python's Decimal conversion after normalizing common separators.
    """
    try:
        if locale:
            # Handles locale-specific separators
            d = parse_decimal(amount_str, locale=locale)
            
            return Decimal(d)
        # Normalize: allow commas or spaces as thousands separators, comma or dot as decimal
        norm = amount_str.strip().replace('\u00A0', '')
        # If it contains both comma and dot, assume comma thousands and dot decimal or vice versa
        if ',' in norm and '.' in norm:
            # heuristic: last separator is decimal (if comma appears after the dot, replace the comma with the decimal point(dot) and get rid of the dot)
            if norm.rfind(',') > norm.rfind('.'):
                norm = norm.replace('.', '')
                norm = norm.replace(',', '.')
            else:
                # else just eliminate the comma only
                norm = norm.replace(',', '')
        else:
            # single separator: replace comma with dot
            norm = norm.replace(',', '.')
        return Decimal(norm) # Preserve precision
    except (InvalidOperation, ValueError) as e:
        raise CurrencyError(f"Invalid amount '{amount_str}': {e}")


def _get_minor_units(currency: str) -> int:
    # Normalizes the code to uppercase and returns decimal places from MINOR_UNITS. Defaults to 2 decimal places
    return MINOR_UNITS.get(currency.upper(), 2)


def _quantize_amount(amount: Decimal, currency: str) -> Decimal:
    # Get the number of decimal places for the currency and quantize the amount accordingly
    # round to the correct minor-unit scale for the currency and ensure consustent rounding behavior
    places = _get_minor_units(currency)
    
    # Create a Decimal with the correct scale
    exp = Decimal('1').scaleb(-places)
    return amount.quantize(exp, rounding=ROUND_HALF_UP)


def format_amount(amount: Decimal, currency: str, locale: str | None = None) -> str:
    
    # Get the number of decimal places for the currency
    places = _get_minor_units(currency)
    
    # Quantize the amount to the correct scale
    amt = _quantize_amount(amount, currency)
    
    if locale:
        return format_currency(amt, currency, locale=locale, format=None)
    # fallback simple formatting
    return f"{amt:.{places}f} {currency.upper()}"


def convert(amount: Decimal, from_currency: str, to_currency: str, *, session: requests.Session | None = None) -> dict:
    """Convert amount using exchangerate.host convert endpoint.
    Returns dict: {'query_amount': Decimal, 'result': Decimal, 'rate': Decimal}
    Raises CurrencyError on issues.
    """
    from_c = from_currency.upper()
    to_c = to_currency.upper()
    if session is None:
        session = _requests_session()
    url = f"{API_BASE}/convert"
    params = {'access_key': os.getenv('EXCHANGE_RATE_API_KEY'), 'from': from_c, 'to': to_c, 'amount': str(amount)}
    try:
        resp = session.get(url, params=params, timeout=10)
    except requests.RequestException as e:
        raise CurrencyError(f"Network error: {e}")
    if resp.status_code != 200:
        raise CurrencyError(f"API error: HTTP {resp.status_code}")
    data = resp.json()
    if not data.get('success', True):
        raise CurrencyError(f"API error: {data}")
    try:
        result = Decimal(str(data['result']))
        rate = Decimal(str(data.get('info', {}).get('rate', result / Decimal(str(data.get('query', {}).get('amount', '1'))))))
    except Exception as e:
        raise CurrencyError(f"Failed to parse API response: {e}")
    return {'query_amount': Decimal(str(data.get('query', {}).get('amount', str(amount)))), 'result': result, 'rate': rate}


if __name__ == '__main__':
    # quick manual test
    from decimal import Decimal
    a = Decimal('100')
    try:
        res = convert(a, 'USD', 'EUR')
        print('Converted:', res)
        print('Formatted:', format_amount(res['result'], 'EUR', locale='en_US'))
    except CurrencyError as e:
        print('Error:', e)
