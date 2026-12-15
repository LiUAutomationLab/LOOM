"""Which dimension of a drawing a toleranced size of the model is (dimensioning audit 2026-12-13, DM-156).

Two sizes of a part can have the same value, so a value on the sheet says nothing about where it comes from. Each toleranced size is therefore moved a little and the part is
built again: the dimension that was that size and changed by the same amount is the one. What is found is marked on the features `drawing_features.extract` gave, and
drawing_dimensions.py writes the tolerance behind the value; what is not found is said on the sheet, never left out in silence."""
from __future__ import annotations

NEAR = 2e-7      # metres


def shown(text: str, value_mm: str) -> str:
    """A size with its tolerance as a drawing has it: '60 H7', '60 ±0.1', '59.9 to 60.1', '60 MIN', '[60]' for a theoretically exact size (framed on the sheet)."""
    from mtstudio.kernel import tolerances
    found = tolerances.read(text)
    if not found:
        return value_mm
    if found['kind'] == 'basic':
        return f'[{value_mm}]'
    if found['kind'] in ('min', 'max'):
        return f'{value_mm} {found["kind"].upper()}'
    if found['kind'] == 'limits':
        sign = value_mm[0] if value_mm[:1] in 'ØR' else ''
        return f'{sign}{found["smallest"] * 1000:.6g} to {sign}{found["largest"] * 1000:.6g}'
    return f'{value_mm} {found["text"].replace(" ", "/", 1) if found["kind"] == "deviations" else found["text"]}'


def mark(extraction: dict, moved: dict, size: dict) -> bool:
    """Write the tolerance of `size` ({'size_m', 'delta_m', 'tolerance'}) on the features of `extraction` it is seen in, `moved` being the same part with that size
    `delta_m` longer. True when at least one dimension took it."""
    value, delta, text = size['size_m'], size['delta_m'], size['tolerance']
    fits = lambda before, after: abs(before - value) <= NEAR and abs(after - before - delta) <= max(NEAR, abs(delta) * 1e-3)
    features, others = extraction['features'], moved['features']
    if len(features) != len(others):
        return False
    done = False
    for feature, other in zip(features, others):
        for kind, factor in (('circles', 2), ('holes', 2), ('arcs', 1), ('diameters', 2)):
            if len(feature[kind]) != len(other[kind]):
                continue
            for item, after in zip(feature[kind], other[kind]):
                if any(fits(item['radius'] * times, after['radius'] * times) for times in {factor, 1}):
                    item['tolerance'] = text if fits(item['radius'] * factor, after['radius'] * factor) or factor == 1 else _doubled(text, value)
                    done = True
        if feature['kind'] == 'hole' and feature.get('radius') and other.get('radius') and (fits(feature['radius'] * 2, other['radius'] * 2) or fits(feature['radius'], other['radius'])):
            from mtstudio.kernel.drawing_features import _mm
            told = text if fits(feature['radius'] * 2, other['radius'] * 2) or not text else _doubled(text, value)
            plain = f'Ø{_mm(2 * feature["radius"])}'
            if feature.get('text', '').startswith(plain):
                feature['text'], feature['tolerance'], done = shown(told, plain) + feature['text'][len(plain):], told, True
    if done:
        return True
    found = _distance(extraction, moved, fits)
    if found:
        extraction.setdefault('toleranced', []).append({**found, 'tolerance': text, 'chosen': bool(size.get('chosen'))})
    return bool(found)


def settle(extraction: dict) -> None:
    """A size marked for the drawing (audit DM-155) takes the place of the one from the edge of the part that says the same over again: its far end is no longer measured
    from the edge, unless that size was marked too or has a tolerance of its own. Called when every size is marked."""
    rows = extraction.get('toleranced') or []
    for row in rows:      # a hole's centre is shown where the hole is a circle, as its own coordinate is (collect_coordinates)
        feature = next((feature for feature in extraction['features'] if row.get('item') and any(item is row['item'] for item in feature['coords'])), None)
        if feature and row['item'].get('centre'):
            row['drawn'] = {**row['item'], 'centre_axis': row['item'].get('centre_axis') or feature['axis'],
                            **({'opens': tuple(-c for c in feature['axis'])} if feature.get('kind') == 'hole' and feature.get('through') is False and feature.get('axis') else {})}
    kept = {(row['axis'], round(row['to'], 7)) for row in rows if row['from'] is None}
    for row in rows:
        if not row.get('chosen') or row['from'] is None or (row['axis'], round(row['to'], 7)) in kept:
            continue
        for feature in extraction['features']:
            if any(item is row['item'] for item in feature['coords']):
                feature['coords'] = [item for item in feature['coords'] if item is not row['item']]


def rounds(extraction: dict) -> list[dict]:
    """The round faces that took a tolerance, for the STEP file: [{'radius', 'centre', 'axis', 'lower_m', 'upper_m'}] of the diameter."""
    from mtstudio.kernel import tolerances
    out = []
    for feature in extraction['features']:
        rows = [(item, item['centre'], item.get('axis') or feature.get('axis')) for kind in ('circles', 'holes', 'diameters') for item in feature[kind] if item.get('tolerance')]
        rows += [(feature, feature['start'], feature['axis'])] if feature['kind'] == 'hole' and feature.get('tolerance') else []
        for item, centre, axis in rows:
            found = tolerances.read(item['tolerance'], 2 * item['radius'])
            if axis and found['lower'] is not None and found['upper'] is not None:
                out.append({'radius': item['radius'], 'centre': tuple(centre), 'axis': tuple(axis), 'lower_m': found['lower'], 'upper_m': found['upper']})
    return out


def _doubled(text, radius):
    """A tolerance on a radius, for the drawing's diameter: everything counts twice. A fit class is written out, because H7 on the radius is not H7 on the diameter."""
    from mtstudio.kernel import tolerances
    found = tolerances.read(text, radius)
    if not found or found['kind'] not in ('symmetric', 'deviations', 'fit', 'limits'):
        return text
    if found['kind'] == 'limits':
        return f'{found["smallest"] * 2000:.6g}..{found["largest"] * 2000:.6g}'
    number = lambda metres: f'{metres * 1000:+.6g}' if metres else '0'
    return f'±{found["upper"] * 2000:.6g}' if found['kind'] == 'symmetric' else f'{number(found["upper"] * 2)} {number(found["lower"] * 2)}'


def _distance(extraction, moved, fits):
    """Two coordinates on one axis that are `value` apart and move `delta` apart: from the datum first, then inside one feature, then between two features."""
    datum, datum2 = extraction['datum'], moved['datum']
    best = None
    for index, axis in enumerate('xyz'):
        rows = []
        for number, (feature, other) in enumerate(zip(extraction['features'], moved['features'])):
            here, there = ([item for item in part['coords'] if item['axis'] == axis] for part in (feature, other))
            if len(here) == len(there):
                rows += [(number, item, after) for item, after in zip(here, there)]
        for number, item, after in rows:
            if fits(item['value'] - datum[index], after['value'] - datum2[index]):
                return {'axis': axis, 'from': None, 'to': item['value']}
        for at, (number, item, after) in enumerate(rows):
            for number2, item2, after2 in rows[at + 1:]:
                low, high = sorted(((item['value'], after['value'], item), (item2['value'], after2['value'], item2)), key=lambda row: row[0])
                if fits(high[0] - low[0], high[1] - low[1]) and (best is None or number == number2 and not best['same']):
                    best = {'axis': axis, 'from': low[0], 'to': high[0], 'same': number == number2, 'point': low[2].get('point'), 'item': high[2]}
    return best
