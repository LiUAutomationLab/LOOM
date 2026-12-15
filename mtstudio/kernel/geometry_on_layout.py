"""A part on a copy of a sketch block (audit SK-137, 2026-12-14): the layout of an assembly is a sketch with blocks, each block is made a part, and each
copy of it carries an instance. When the sketch changes, or its copies move as a flat mechanism, the parts go along.

The sketch's plane says where its copies stand: plane['drawn']['copies'] = {name: {block, scale, origin, along}} (sketch._build). The part's own origin
goes on the copy's base point, its x axis along the copy's, its z axis along the normal of the sketch."""
from __future__ import annotations

import math


def frame_of(plane, copy):
    """The 3 x 4 matrix that takes a part from its own origin onto a copy."""
    copies = ((plane or {}).get('drawn') or {}).get('copies') or {}
    if copy not in copies:
        there = f'Its copies are {", ".join(list(copies)[:12])}' if copies else 'It has no copies of a block'
        raise ValueError(f'The sketch has no copy called {copy!r}. {there}')
    row = copies[copy]
    if abs(row['scale'] - 1) > 1e-9:
        raise ValueError(f'{copy} is drawn {row["scale"]:g} times the size of its block, and a part has one size. Set the scale of the copy to 1')
    x = [b - a for a, b in zip(row['origin'], row['along'])]
    size = math.hypot(*x)
    x, z = [c / size for c in x], [c / math.hypot(*plane['normal']) for c in plane['normal']]
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    return [[x[i], y[i], z[i], row['origin'][i]] for i in range(3)]


def place_wrap(impl):
    def run(raw):
        if not raw.get('onSketch'):
            if raw.get('copy'):
                raise ValueError('Give the sketch that holds the copy too (onSketch)')
            return impl(raw)
        if not raw.get('copy'):
            raise ValueError('Say which copy of the sketch the part goes on')
        from mtstudio.kernel.geometry_kernel import _transformed
        if raw.get('moveGrounded') is False and str((raw['solid'].get('properties') or {}).get('Grounded', '')).lower() in ('yes', 'true'):
            raise ValueError('This part is grounded. Enable Move grounded to reposition it.')
        return _transformed(impl({**raw, 'moveGrounded': True}), kind='frame', matrix=frame_of(raw['onSketch'], raw['copy']))      # turned and shifted on the copy first, then taken there
    return run
