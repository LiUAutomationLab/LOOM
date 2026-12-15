"""One hole, one text (audit DM-157): a hole with a callout placed by hand does not get the automatic one, and the one by hand says what the automatic one
would have said, with the number of equal holes and the tolerance."""
import math

KINDS = ('hole', 'diameter')
MISS = 1e-4      # m: a click is on the rim or at the centre


def of_rows(rows, frames):
    """The callouts by hand that can take the place of an automatic one: [{'number', 'point', 'view', 'said'}]. One on a view that is gone takes nothing."""
    first = next(iter(frames), None)
    return [{'number': number, 'point': tuple(c / 1000 for c in row['points'][0]), 'view': row['view'] or first, 'said': None}
            for number, row in enumerate(rows or (), 1) if row['kind'] in KINDS and (row['view'] or first) in frames]


def _on(point, start, axis, radius):
    away = [a - b for a, b in zip(point, start)]
    along = sum(a * b for a, b in zip(away, axis))
    off = math.hypot(*(a - along * b for a, b in zip(away, axis)))
    return min(abs(off - (radius or 0.0)), off) <= MISS


def take(held, text, rounds, single=None):
    """The role of the callout by hand that says `text` for these rounds [(start, axis, radius)], or None. A second one on an equal hole says `single`."""
    mine = [row for row in held if row['said'] is None and any(axis and _on(row['point'], start, axis, radius) for start, axis, radius in rounds)]
    for place, row in enumerate(mine):
        row['said'] = text if not place else single or text
        row['round'] = next((start, axis, radius or 0.0) for start, axis, radius in rounds if axis and _on(row['point'], start, axis, radius))
    return (f"view:{mine[0]['view']}:hand:{mine[0]['number']}", mine[0]['view']) if mine else None


def said(held, number):
    """{'said', 'round'} of the callout with this number, or {}: what it says, and the round its leader comes from."""
    return next(({'said': row['said'], 'round': row['round']} for row in held if row['number'] == number and row['said']), {})


def from_model(rows, frames, meshes, toleranced=()):
    """The same for a sheet with overall sizes or none, where nothing was called out: each callout by hand gets its text from the model, with the tolerance."""
    held = of_rows(rows, frames)
    if not held or not meshes:
        return held
    from mtstudio.kernel.drawing_features import extract
    from mtstudio.kernel.drawing_tolerances import mark
    extraction = extract(meshes)
    for row in toleranced:
        if row.get('meshes'):
            mark(extraction, extract(list(row['meshes'])), row)
    for feature in extraction['features']:
        if feature['kind'] == 'hole' and feature.get('axis') and feature.get('start') and feature.get('text'):
            take(held, feature['text'], [(feature['start'], feature['axis'], feature.get('radius'))])
    return held
