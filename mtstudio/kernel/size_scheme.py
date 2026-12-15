"""The sizes a drawing of a part needs, as lines on the model itself (dimensioning audit DM-146).

The same features and coordinates the drawing engine works from (drawing_features.py, drawing_dimensions.collect_coordinates), so the model and its sheet ask for the same sizes: the
distance of every face and hole from the lower corner of the part, each diameter and radius once, and the callout of every hole. Sizes with a tolerance show it."""
from __future__ import annotations

from mtstudio.kernel.drawing_dimensions import collect_coordinates
from mtstudio.kernel.drawing_features import _mm, extract
from mtstudio.kernel.drawing_tolerances import mark, settle, shown

MOST = 80


def scheme(meshes, sized=()) -> dict:
    """{'items': [{'from', 'to', 'label', 'note'?}], 'left_out', 'unchecked'}. `sized` are the toleranced sizes of the part, each with the part built a little larger in it."""
    found = extract(meshes)
    for row in sized:
        if row.get('meshes'):
            mark(found, extract(list(row['meshes'])), row)
    settle(found)
    datum, extent = found['datum'], found['extent']
    size = max(b - a for a, b in zip(datum, extent)) or 0.01
    items = []
    for index, axis in enumerate('xyz'):
        beside, up = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[index]
        rows = {}
        for entry in collect_coordinates(found):
            if entry['axis'] == axis and abs(entry['value'] - datum[index]) > 1e-7:
                key = round(entry['value'], 7)
                if key not in rows or entry.get('tolerance') and not rows[key].get('tolerance'):
                    rows[key] = entry
        steps = [(datum[index], entry['value'], entry) for entry in sorted(rows.values(), key=lambda entry: entry['value'])]
        steps += [(row['from'], row['to'], row) for row in found.get('toleranced', ()) if row['from'] is not None and row['axis'] == axis]
        for number, (low, high, entry) in enumerate(steps, 1):      # one row further out for each, as on a sheet
            start, end = list(datum), list(datum)
            start[index], end[index] = low, high
            for point in (start, end):
                point[beside] -= size * (0.06 + 0.055 * number)
                point[up] = datum[up]
            text = _mm(high - low)
            items.append({'from': start, 'to': end, 'label': shown(entry['tolerance'], text) if entry.get('tolerance') else text})
    rounds = {}
    for feature in found['features']:
        if feature['kind'] == 'hole' and feature.get('text'):
            rounds.setdefault(feature['text'], []).append((feature['start'], feature['axis']))
        for kind, sign, factor in (('circles', 'Ø', 2), ('diameters', 'Ø', 2), ('holes', 'Ø', 2), ('arcs', 'R', 1)):
            for item in feature[kind]:
                text = f'{sign}{_mm(item["radius"] * factor)}'
                place = item.get('centre') or item.get('point')
                if place:
                    rounds.setdefault(shown(item['tolerance'], text) if item.get('tolerance') else text, []).append((place, item.get('axis') or feature.get('axis') or (0, 0, 1)))
    for number, (text, places) in enumerate(rounds.items()):
        point, axis = places[0]
        lean = [0.6, 0.35, 0.0] if abs(axis[2]) > 0.7 else [0.0, 0.0, 0.6]
        away = size * (0.14 + 0.05 * (number % 3))
        items.append({'from': list(point), 'to': [p + away * (-a + b) for p, a, b in zip(point, axis, lean)], 'label': f'{len(places)}x {text}' if len(places) > 1 else text, 'note': True})
    unchecked = list(dict.fromkeys(note for feature in found['features'] for note in feature['unchecked']))
    return {'items': items[:MOST], 'left_out': max(0, len(items) - MOST), 'unchecked': unchecked}
