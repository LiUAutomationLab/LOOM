"""Picks found again after a change, marked on the feature that holds them (audit PF-036, 2026-12-08).

pick_memory lists every pick it had to look for again (the face or edge moved out of reach, or the topology changed and the step that made
it settled which one) in its REANCHORED list, but nothing in the Studio collected that list, so a pick could move to another face without a
word. A workspace build now collects it, and each note becomes a `module: text` warning on the module whose text holds a Pick at that point:
the Browser marks that row and the Problems list names it, as SolidWorks flags a feature whose reference was repaired."""
from __future__ import annotations

import contextlib
import re

UNITS = {'mm': 0.001, 'cm': 0.01, 'm': 1.0, 'in': 0.0254}
NUMBER = r'(-?\d+(?:\.\d+)?(?:[eE]-?\d+)?)\s*(mm|cm|m|in)?'
PICK = re.compile(r'Pick\(\s*' + r'\s*,\s*'.join([NUMBER] * 3))
ASSIGN = re.compile(r'^\s*([A-Za-z_]\w*)\.[A-Za-z_]\w*\s*=(.*)$', re.M)
HOW = {'maker': 'the step that made it', 'history': 'its history name', 'signature': 'its shape and place'}
TOLERANCE = 2e-6      # metres: picks are written to a thousandth of a millimetre


@contextlib.contextmanager
def collecting():
    """The picks re-anchored while the body runs, as pick_memory notes ({'what', 'point', 'by'})."""
    from mtstudio.kernel import pick_memory
    notes = []
    token = pick_memory.REANCHORED.set(notes)
    try:
        yield notes
    finally:
        pick_memory.REANCHORED.reset(token)


def _points(text):
    for match in PICK.finditer(text):
        values = match.groups()
        yield [float(values[i]) * UNITS.get(values[i + 1] or 'm', 1.0) for i in (0, 2, 4)]


def holders(source):
    """[(module, [x, y, z] in metres)] for every Pick written in an assignment."""
    return [(match.group(1), point) for match in ASSIGN.finditer(source or '') for point in _points(match.group(2))]


def warnings_for(notes, source):
    """`module: text` warnings, one per module and kind of pick, for the re-anchored picks found in the source."""
    rows, places = [], holders(source)
    for note in notes or []:
        point = note.get('point') or []
        if len(point) != 3:
            continue
        what = 'face' if note.get('what') == 'face' else 'edge' if note.get('what') == 'edge' else 'pick'
        for module, at in places:
            if all(abs(a - b) <= TOLERANCE for a, b in zip(at, point)):
                row = (f'{module}: the picked {what} {note.get("name")} is gone after the change. The {what} at that place is used now: check it, or pick it again'
                       if note.get('by') == 'gone' else f'{module}: a picked {what} moved after the change and was found again by {HOW.get(note.get("by"), "its shape and place")}; '
                       'check that it still picks the one you meant, or pick it again')
                if row not in rows:
                    rows.append(row)
                break
    return rows
