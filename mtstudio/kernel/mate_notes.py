"""What a mate or joint has to say about its own result: a click that found another face than the one it was made on, a joint held at its stop, a pin too
big for its hole. The geometry says it with `note`; the operation's wrapper (`told`) puts the notes on the part it moved, where the Browser marks the
step and the Problems list shows them (gap audit 2026-12-13: AS-057, AS-084, AS-086)."""
from __future__ import annotations

import contextvars
import math

NOTES = contextvars.ContextVar('mt_mate_notes', default=None)
FAR = 0.10       # of the part's size: a click farther than this from the part did not lie on it


def note(text):
    notes = NOTES.get()
    if notes is not None and text not in notes:
        notes.append(text)


def told(impl):
    """The operation with its notes as warnings on the part it gives back (`solid`, the first of a list, or the result itself)."""
    def run(raw):
        if NOTES.get() is not None:      # one operation made of others: the outer one tells
            return impl(raw)
        notes = []
        token = NOTES.set(notes)
        try:
            result = impl(raw)
        except ValueError as error:
            if notes and 'is not there any more' in notes[0]:      # what went wrong first: the face is gone, so whatever was taken instead does not fit
                raise ValueError(f"{notes[0].split(';')[0][0].upper()}{notes[0].split(';')[0][1:]}: click a new one. ({error})") from error
            raise
        finally:
            NOTES.reset(token)
        if not notes or not isinstance(result, dict):
            return result
        for key in ('solid', None):
            part = result if key is None else result.get(key)
            if isinstance(part, dict):
                part = {**part, 'warnings': [*(part.get('warnings') or []), *notes]}
                return part if key is None else {**result, key: part}
        return result
    return run


def part_word(name):
    """The part a written face name is on ("bush.c.drill" -> "bush"), for a sentence; '' when the name says none."""
    first, dot, _ = str(name or '').split('+')[0].partition('.')
    return first if dot else ''


def step_word(name):
    first, dot, rest = str(name or '').split('+')[0].partition('.')
    return (rest if dot else first).split('#')[0]


def lost_pick(shape, item, gap, what, name, same_way):
    """After a mate's click found `item`, `gap` metres away: an error when the face it was made on is gone and this one is only the nearest thing
    left, a note when another face that looks the same way was taken, nothing when all is well."""
    from mtstudio.kernel import pick_memory
    from mtstudio.kernel.face_provenance import same_step
    kind = 'edge' if what == 'edge' else 'face'
    if gap is None or gap <= 1e-6:
        return
    wanted = pick_memory.face_maker(name)
    if wanted:
        try:
            found = pick_memory._maker(shape, item, what)
        except Exception:       # noqa: BLE001 - who made it cannot be told: judged by the distance alone
            found = None
        if found is not None and same_step(found, pick_memory._as_made(wanted, what)):
            return              # the same step's face, wherever it went
        if found is not None:
            on = f' on {part_word(name)}' if part_word(name) else ''
            gone = f'the {kind} clicked{on} (made by {step_word(name)}) is not there any more'
            if not same_way:
                raise ValueError(f'{gone[0].upper()}{gone[1:]}: click a new one')
            note(f'{gone}; the nearest {kind} that faces the same way was taken: check it, or click a new one')
            return
    size = _size(shape)
    if gap > FAR * size:
        note(f'the click lies {gap * 1000:.3g} mm away from the part, and the nearest {kind} was taken: check it, or click it again')


def _size(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_kernel import bbox_limits
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    limits = bbox_limits(box)
    return max(math.dist(limits[:3], limits[3:]), 1e-9)


def fit_note(part_side, target, kind):
    """Why the part a mate moved overlaps its parent, told from what was clicked, or None when it cannot be told."""
    ends = (part_side, target)
    if all(end.get('kind') == 'axis' and end.get('surface') == 'cylinder' for end in ends) and part_side.get('outside') != target.get('outside'):
        pin, hole = (part_side, target) if part_side.get('outside') else (target, part_side)
        if pin['r'] > hole['r'] + 1e-7:
            return f'the pin is {pin["r"] * 2000:.4g} mm and the hole {hole["r"] * 2000:.4g} mm: the pin is too big for it'
    if kind == 'coincident' and {ends[0].get('surface'), ends[1].get('surface')} in ({'cylinder', 'flat face'}, {'cone', 'flat face'}):
        return 'a round face on a flat face puts its middle line in the face, so the part is half inside: choose Tangent to let them touch'
    return None
