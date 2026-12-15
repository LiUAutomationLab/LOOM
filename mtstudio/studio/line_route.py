"""A line class or a slope put on a route that pipes run on already (seen in the app 2026-12-14).

Line class and Slope give back the route they were given, with a class or a fall on it. The pipe laid before still read the old route, so a slope changed nothing
in the model and said nothing. Now every piece on that route reads the new one; deleting the step puts them back (shown_pairs.give_back).
"""
from __future__ import annotations

import re

CARRIES = ('Geometry.Pipes.PipeSpec', 'Geometry.Pipes.PipeSlope')


def _move(source, old, new, skip, wanted):
    """(the source with `route = old` written as `route = new` in each wanted module but `skip`, their names)."""
    from mtstudio.studio.studio_commands import _rows
    spans, names = [], []
    for key, row in _rows(source).items():
        span = row.get('binding_spans', {}).get('route')
        if key != skip and span and wanted(row['class']) and source[slice(*span)].strip() == old:
            spans.append(span)
            names.append(key)
    for start, end in sorted(spans, reverse=True):
        source = source[:start] + new + source[end:]
    return source, names


def follow(source, name, class_name, bindings):
    """(source, names): the pieces on the route that the new step `name` was given now run on the route it gives back."""
    route = str(bindings.get('route') or '').strip()
    if class_name not in CARRIES or not re.fullmatch(r'\w+\.\w+', route):
        return source, []
    return _move(source, route, f'{name}.route', name, lambda other: other.startswith('Geometry.Pipes.') and other != class_name)


def let_go(source, name):
    """The source with the pieces on the route of step `name` back on the route it was given."""
    from mtstudio.studio.studio_commands import _rows
    row = _rows(source).get(name)
    span = (row or {}).get('binding_spans', {}).get('route')
    if not span or row['class'] not in CARRIES:
        return source
    return _move(source, f'{name}.route', source[slice(*span)].strip(), name, lambda other: True)[0]
