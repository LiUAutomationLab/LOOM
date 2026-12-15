"""Quotes and traced numbers: the checks that stop an agent from writing a number nobody can trace.

Two workspaces asked for these as shared guards (Documentation: `verify_quote`, and "every number in agent-written text is a reference";
Drawings: "every note traces to a model or part property"). They live here once:

  verify_quote(document, quote, value)   the quote occurs word for word in the document, and a number it supports is in the quote
  untraced_numbers(text, known)          the numbers in a text that match no known value, so a person or a guard can ask where they came from

`known` is a list of the values the harness can vouch for: ledger records (computed, cited, asserted) and model values. A number matches
when it equals a known value, or a known value converted to a unit the text may have used (m to mm, kg to g...). Identifier-like numbers in a requirement id, a verdict id or a standard's name (R-2.1, V12, ISO 273, M5) are not quantities and are skipped.
"""
from __future__ import annotations

import re

SCALES = (1.0, 1e3, 1e-3, 1e6, 1e-6)   # a number WITH a unit may be a known value in a neighbouring unit (mm for m, MPa for Pa); a bare number must match exactly
IDENTIFIER = re.compile(r'\b(?:(?:table|clause|section|figure|item|step|page|row)\s+\d+(?:\.\d+)*|(?:ISO|DIN|EN|ASTM|IEC|SS|ANSI|ASME|BS|JIS)[-\s]?\d+(?:[.:-]\d+)*|(?!(?:mm|cm|dm|km|um|m|in|ft)[23]\b)[A-Za-z]{1,3}-?\d+(?:\.\d+)*|\d+(?:\.\d+){2,})\b', re.I)   # ISO 273, R-2.1, M5, V12, 1.2.3: names, not quantities (mm3, cm3, m2 are units)


def _norm(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip().lower()


NUMBER = r'(?<![\w.])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?'


def numbers_in(text: str) -> list[float]:
    found = []
    for token in re.findall(NUMBER, str(text)):
        try:
            found.append(float(token.replace(',', '')))
        except ValueError:
            continue
    return found


def verify_quote(document: str, quote: str, value=None, noun: str = 'source') -> None:
    """The quote must occur in the document word for word, and when the value is a number it must be one of the numbers in the quote."""
    if len(_norm(quote)) < 8:
        raise ValueError(f'Quote more of the {noun}: a few words is not enough to show where the number comes from.')
    if _norm(quote) not in _norm(document):
        raise ValueError(f'That quote does not occur in the {noun} that was read, so it cannot be cited.')
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not any(abs(number - value) <= 1e-9 * max(1.0, abs(value)) for number in numbers_in(quote)):
            raise ValueError(f'The number {value:g} does not appear in the quote, so the quote does not support it.')


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


WITH_UNIT = re.compile(r'(?<![\w.])(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*([A-Za-z\u00b0%][A-Za-z0-9/%\u00b0]*)?')


def untraced_numbers(text, known: list[float]) -> list[float]:
    """The numbers written in the text that equal none of the known values. A bare number has to match one exactly; a number with a unit may also match in a
    neighbouring unit (120 mm for 0.12 m), by the factor of its unit's family. Signs are ignored. Identifiers (R-2.1, ISO 273) are not quantities."""
    if not isinstance(text, str):
        return []
    from mtstudio.harness import units
    cleaned = IDENTIFIER.sub(' ', text)
    values = [abs(float(item)) for item in known if isinstance(item, (int, float)) and not isinstance(item, bool)]
    out = []
    for found in WITH_UNIT.finditer(cleaned):
        try:
            number = abs(float(found.group(1).replace(',', '')))
        except ValueError:
            continue
        unit = found.group(2) or ''
        family = units.family(unit) if unit else None
        factors = [1.0] if not family else [1.0] + [units.FAMILIES[family][units.normal(unit)] * scale for scale in SCALES]
        if not any(_close(number * factor, value) for value in values for factor in factors):
            out.append(number)
    return out
