"""Units for requirements and results: enough to compare a limit in millimetres with a result in metres, and to refuse a mismatch.

Each unit belongs to a family and has a factor to the family's base unit. Money units are separate families on purpose: there is no
exchange rate here, so a limit in SEK is never compared with a result in USD. Nothing is guessed; an unknown or mismatched unit is an error.
"""
from __future__ import annotations

import re

FAMILIES = {
    'length': {'m': 1.0, 'mm': 1e-3, 'cm': 1e-2, 'km': 1e3, 'um': 1e-6, 'in': 0.0254, 'ft': 0.3048},
    'area': {'m2': 1.0, 'mm2': 1e-6, 'cm2': 1e-4},
    'volume': {'m3': 1.0, 'mm3': 1e-9, 'cm3': 1e-6, 'l': 1e-3},
    'second moment': {'m4': 1.0, 'cm4': 1e-8, 'mm4': 1e-12},      # of area, as a section's stiffness in bending is stated
    'mass': {'kg': 1.0, 'g': 1e-3, 't': 1e3, 'lb': 0.45359237},
    'angle': {'deg': 1.0, 'rad': 57.29577951308232},
    'time': {'s': 1.0, 'ms': 1e-3, 'min': 60.0, 'h': 3600.0, 'day': 86400.0},
    'force': {'n': 1.0, 'kn': 1e3},
    'torque': {'nm': 1.0, 'knm': 1e3},
    'pressure': {'pa': 1.0, 'kpa': 1e3, 'mpa': 1e6, 'gpa': 1e9, 'mbar': 100.0, 'bar': 1e5, 'psi': 6894.757293168, 'ksi': 6894757.293168},
    'current': {'a': 1.0, 'ma': 1e-3, 'ua': 1e-6, 'ka': 1e3},
    'voltage': {'v': 1.0, 'mv': 1e-3, 'kv': 1e3},
    'energy': {'j': 1.0, 'mj': 1e-3, 'kj': 1e3},
    'frequency': {'hz': 1.0, 'khz': 1e3, 'mhz': 1e6},
    'temperature': {'k': 1.0, 'degc': 1.0},   # differences (dT), not readings: no offset between kelvin and degrees Celsius is applied
    'power': {'w': 1.0, 'kw': 1e3},
    'speed': {'m/s': 1.0, 'mm/s': 1e-3, 'm/min': 1 / 60, 'km/h': 1 / 3.6, 'ft/s': 0.3048, 'ft/min': 0.3048 / 60},
    'rotation speed': {'rpm': 1.0, 'r/min': 1.0, '1/min': 1.0},
    'flow': {'m3/s': 1.0, 'm3/h': 1 / 3600, 'l/s': 1e-3, 'l/min': 1e-3 / 60},
    'density': {'kg/m3': 1.0},
    'count': {'': 1.0, 'count': 1.0},
    'ratio': {'ratio': 1.0, '%': 0.01},
    'sek': {'sek': 1.0}, 'usd': {'usd': 1.0}, 'eur': {'eur': 1.0},
}
CANONICAL = {'N': 'n', 'kN': 'kn', 'Pa': 'pa', 'kPa': 'kpa', 'MPa': 'mpa', 'GPa': 'gpa', 'W': 'w', 'kW': 'kw', 'L': 'l'}
DISPLAY = {'nm': 'Nm', 'knm': 'kNm', 'n': 'N', 'kn': 'kN', 'pa': 'Pa', 'kpa': 'kPa', 'mpa': 'MPa', 'gpa': 'GPa', 'w': 'W', 'kw': 'kW', 'l': 'L', 'sek': 'SEK', 'usd': 'USD', 'eur': 'EUR',
           'a': 'A', 'ma': 'mA', 'ua': 'uA', 'ka': 'kA', 'v': 'V', 'mv': 'mV', 'kv': 'kV', 'j': 'J', 'mj': 'mJ', 'kj': 'kJ', 'hz': 'Hz', 'khz': 'kHz', 'mhz': 'MHz', 'k': 'K', 'degc': '°C'}
_BY_UNIT = {unit: family for family, units in FAMILIES.items() for unit in units}


def normal(unit) -> str:
    """The unit spelled the way this module keys it: lower case, m^3 written m3, no spaces."""
    text = str(unit or '').strip()
    text = text.replace('·', '').replace('⋅', '')   # N·m and N⋅m are Nm
    text = text.replace('µ', 'u').replace('μ', 'u')   # the micro sign and the Greek mu both mean micro: µm, μm
    text = CANONICAL.get(text, text).lower().replace('^', '').replace('²', '2').replace('³', '3').replace('°', 'deg')
    return re.sub(r'\s+', '', text)


def family(unit) -> str | None:
    """The family a unit belongs to (length, mass, pressure, ...), or None when it is not a known unit."""
    return _BY_UNIT.get(normal(unit))


def known(unit) -> bool:
    return normal(unit) in _BY_UNIT


def label(unit) -> str:
    """The unit as it is shown to a person."""
    key = normal(unit)
    return DISPLAY.get(key, key)


def convert(value: float, source, target) -> float:
    """value in `source` expressed in `target`; both must be known units of the same family."""
    a, b = normal(source), normal(target)
    if a == b:
        return value
    if a not in _BY_UNIT:
        raise ValueError(f'Unknown unit {source!r}.')
    if b not in _BY_UNIT:
        raise ValueError(f'Unknown unit {target!r}.')
    if _BY_UNIT[a] != _BY_UNIT[b]:
        raise ValueError(f'{label(source)} is a {_BY_UNIT[a]} and {label(target)} is a {_BY_UNIT[b]}; they cannot be compared.')
    family = FAMILIES[_BY_UNIT[a]]
    return value * family[a] / family[b]
