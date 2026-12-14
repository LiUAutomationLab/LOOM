"""Indicative material prices in SEK per kg, from open Swedish data. A proof of concept, never a quote.

Live estimate = the library's rough cost_usd_kg x (producer price index now / index at the base month) x SEK per USD.
 * SEK per USD: the Riksbank's open API (https://api.riksbank.se/swea/v1, series SEKUSDPMI, free; calls are limited per IP).
 * Price index: Statistics Sweden's open PxWeb API, table PPI2020M (Producer Price Index by products, 2020=100), CC0.
Only materials listed in MAPPING get a live estimate. Copper and brass are left out on purpose: SCB suppresses the copper
series (SPIN 24.44, '..'), and the wider non-ferrous groups include precious metals, so they would mislead.

A 'my-price' (a typed supplier quote) always wins over a live estimate and is never overwritten by a refresh.
Results live in <library>/materials_prices.json. A refresh only PROPOSES changes; nothing is written until applied.
Network or API failures are reported, never raised, and the last good file stays as it was.
"""
import http.client
import json
import math
import socket
import urllib.request
from datetime import date, datetime
from pathlib import Path

PRICE_FILE = 'materials_prices.json'
STALE_DAYS = 30
BASE_MONTH = '2025M01'            # assumed price level of the library's rough cost_usd_kg values
RIKSBANK_URL = 'https://api.riksbank.se/swea/v1/Observations/Latest/SEKUSDPMI'
SCB_URL = 'https://api.scb.se/OV0104/v1/doris/en/ssd/PR/PR0301/PR0301G/PPI2020M'
SCB_PAGE = 'https://www.scb.se/en/services/open-data-api/'
USER_AGENT = 'MTStudio-material-prices/1.0 (open data client)'

# SPIN 2015 product group per material, chosen by what the material is made of. Stainless uses the iron and steel
# group too, which ignores nickel and chromium swings: that is the loosest mapping and it says so in the reason.
STEEL = ('24.1', 'Basic iron and steel and ferro-alloys')
ALUMINIUM = ('24.42', 'Aluminium')
MAPPING = {
    **{name: (*STEEL, 'steel') for name in ['Steel', 'Steel A36', 'Steel S355', 'Steel 1018', 'Steel 1045', 'Steel 4140', 'Steel 4340']},
    **{name: (*STEEL, 'loose: stainless also follows nickel and chromium') for name in ['Stainless Steel', 'Stainless Steel 304', 'Stainless Steel 316']},
    **{name: (*ALUMINIUM, 'aluminium') for name in ['Aluminium 6061', 'Aluminium 7075', 'Aluminium 1100', 'Aluminium 2024', 'Aluminium 3003',
                                                   'Aluminium 5052', 'Aluminium 5083', 'Aluminium 6063', 'Aluminium 6082']},
}


class _PreferIPv4(http.client.HTTPSConnection):
    """Connect over IPv4 when the host has an address for it. On some Windows networks the first IPv6 attempt to SCB hangs
    for about 21 seconds before falling back; curl avoids that, and so do we. No IPv4 address: the normal connect."""

    def connect(self):
        try:
            address = socket.getaddrinfo(self.host, self.port, socket.AF_INET, socket.SOCK_STREAM)[0][4]
        except OSError:
            return super().connect()
        sock = socket.create_connection(address, self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PreferIPv4Handler(urllib.request.HTTPSHandler):
    def https_open(self, request):
        return self.do_open(_PreferIPv4, request, context=self._context)


_OPENER = urllib.request.build_opener(_PreferIPv4Handler())


def _http(url, body=None):
    """GET, or POST with a JSON body; returns parsed JSON."""
    data = json.dumps(body).encode('utf-8') if body is not None else None
    headers = {'User-Agent': USER_AGENT, **({'Content-Type': 'application/json'} if data else {})}
    with _OPENER.open(urllib.request.Request(url, data=data, headers=headers), timeout=20) as response:
        return json.loads(response.read().decode('utf-8'))


def _month_label(code):
    return f'{code[:4]}-{code[5:]}'


def fetch_fx(http=_http):
    """SEK per 1 USD, latest, from the Riksbank: (value, date text)."""
    row = http(RIKSBANK_URL)
    value = float(row['value'])
    if not value > 0:
        raise ValueError('The Riksbank returned no exchange rate.')
    return value, str(row['date'])


def fetch_index(codes, base_month=BASE_MONTH, http=_http):
    """{code: (value at base month, latest value, latest month)} from SCB; a code with no usable numbers is left out.
    Two small queries (the base month, then the latest month) keep the answer fast."""
    def query(selection):
        body = {'query': [{'code': 'SPIN2015', 'selection': {'filter': 'item', 'values': sorted(codes)}},
                          {'code': 'ContentsCode', 'selection': {'filter': 'item', 'values': ['000000SA']}},
                          {'code': 'Tid', 'selection': selection}], 'response': {'format': 'json'}}
        series = {}
        for item in http(SCB_URL, body)['data']:
            code, month = item['key']
            try:
                series.setdefault(code, {})[month] = float(item['values'][0])
            except (ValueError, TypeError):
                continue                  # '..' means SCB has no figure for that month
        return series
    base = query({'filter': 'item', 'values': [base_month]})
    latest = query({'filter': 'top', 'values': ['1']})
    found = {}
    for code, months in latest.items():
        if months and base_month in base.get(code, {}):
            month = max(months)
            found[code] = (base[code][base_month], months[month], month)
    return found


def _read(library_root):
    path = Path(library_root) / PRICE_FILE
    try:
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    except ValueError:
        return {}


def _write(library_root, prices):
    (Path(library_root) / PRICE_FILE).write_text(json.dumps(prices, indent=1, ensure_ascii=False, sort_keys=True), encoding='utf-8')


def _age_days(entry, today):
    try:
        return (today - datetime.strptime(entry['date'], '%Y-%m-%d').date()).days
    except (KeyError, ValueError):
        return None


def listing(library_root, today=None):
    """Every stored price with its age; entries older than STALE_DAYS are marked stale."""
    today = today or date.today()
    out = {}
    for name, entry in _read(library_root).items():
        age = _age_days(entry, today)
        out[name] = {**entry, 'age_days': age, 'stale': age is None or age > STALE_DAYS}
    return out


def propose(library_root, http=_http, today=None, base_month=BASE_MONTH):
    """Fetch and compute new live estimates; returns a proposal and writes nothing.
    {'items': [...], 'errors': [...], 'fx': SEK per USD, 'fx_date', 'base_month', 'unsupported': [...]}"""
    from mtstudio.kernel import materials
    today = today or date.today()
    stored = _read(library_root)
    table = materials.catalog(library_root)
    result = {'items': [], 'errors': [], 'kept': [], 'fx': None, 'fx_date': None, 'base_month': base_month,
              'unsupported': ['Copper', 'Brass', 'Brass C360']}
    try:
        fx, fx_date = fetch_fx(http)
        result.update(fx=fx, fx_date=fx_date)
    except Exception as error:            # offline, rate limited, changed API: report and carry on
        result['errors'].append(f'Riksbank exchange rate: {error}')
        return result
    wanted = {name: spec for name, spec in MAPPING.items() if name in table and table[name].get('cost_usd_kg')}
    try:
        index = fetch_index({spec[0] for spec in wanted.values()}, base_month, http)
    except Exception as error:
        result['errors'].append(f'SCB price index: {error}')
        return result
    for name, (code, label, how) in sorted(wanted.items()):
        if stored.get(name, {}).get('kind') == 'my-price':
            result['kept'].append(name)   # your own quote always wins
            continue
        if code not in index:
            result['errors'].append(f'No SCB index for {label} ({code}) at {_month_label(base_month)}.')
            continue
        base, latest, month = index[code]
        new = round(table[name]['cost_usd_kg'] * fx * latest / base, 2)
        old = stored.get(name, {}).get('price_sek_kg')
        result['items'].append({
            'material': name, 'old': old, 'new': new, 'price_sek_kg': new, 'date': today.isoformat(), 'kind': 'live-estimate',
            'source': f'Library cost x SCB PPI {label} ({code}) {_month_label(month)} / {_month_label(base_month)} x Riksbank SEK/USD {fx:g} ({fx_date}); {how}',
            'source_url': SCB_PAGE, 'index_month': month,
        })
    return result


def apply_items(library_root, items):
    """Write approved proposal items. My-price entries are never replaced; bad items are skipped and counted."""
    prices = _read(library_root)
    written, skipped = [], 0
    for item in items if isinstance(items, list) else []:
        name = str(item.get('material', ''))
        price = item.get('price_sek_kg')
        if (name not in MAPPING or item.get('kind') != 'live-estimate' or type(price) not in {int, float}
                or not math.isfinite(price) or not 0 < price < 1e6 or prices.get(name, {}).get('kind') == 'my-price'):
            skipped += 1
            continue
        prices[name] = {'price_sek_kg': round(float(price), 2), 'source': str(item.get('source', ''))[:400],
                        'source_url': str(item.get('source_url', ''))[:200], 'date': str(item.get('date') or date.today().isoformat()), 'kind': 'live-estimate'}
        written.append(name)
    if written:
        _write(library_root, prices)
    return {'written': written, 'skipped': skipped}


def set_mine(library_root, name, price_sek_kg, today=None):
    """Set a typed supplier price (SEK per kg) for a material, or clear it with None."""
    from mtstudio.kernel import materials
    if name not in materials.catalog(library_root):
        raise ValueError(f'Unknown material {name!r}.')
    prices = _read(library_root)
    if price_sek_kg is None or price_sek_kg == '':
        prices.pop(name, None) if prices.get(name, {}).get('kind') == 'my-price' else None
    else:
        if type(price_sek_kg) not in {int, float} or not math.isfinite(price_sek_kg) or not 0 < price_sek_kg < 1e6:
            raise ValueError('The price must be a number of SEK per kg above 0.')
        prices[name] = {'price_sek_kg': round(float(price_sek_kg), 2), 'source': 'Your own price (supplier quote)', 'source_url': '',
                        'date': (today or date.today()).isoformat(), 'kind': 'my-price'}
    _write(library_root, prices)
    return {'name': name, 'price': prices.get(name)}
