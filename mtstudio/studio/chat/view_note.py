"""What the person is looking at and pointing at, as a few lines at the end of their message (Chat agent plan, steps 1 and 2).

    [view] file=Chair.mt workspace=design tab=model
    selected: face armrestPadLeft.top (flat, 82 x 240 mm)
    hidden: seatCushion, backrestShell
    section: x = 0 mm
    [mark 1] circle on armrestPadLeft.top, centre at (12, 80, 610) mm, 25 mm across
    front edge 40 mm away, left edge 29 mm away
    change only: armrestPadLeft

The panel sends one small record (the view, the pick, the marks, what may change); code checks it here and writes the lines, so no model ever retells
a place. The Chat's model reads them after the question, where a new click changes nothing before it (the prompt is reused up to the first changed
token), and the same text goes to the agent that builds. A turn keeps its lines, so an earlier message reads the same in the next prompt.

The camera is never given as numbers: when the message says left, right, front or behind, one line says which way those are on the screen.
"""
from __future__ import annotations

import re

NAMES = 3             # names listed before "and n more"
MARKS = 3
SHAPES = ('spot', 'circle', 'line', 'arrow')
MAX_CHARS = 2400
SIDES = re.compile(r'\b(left|right|front|back|behind|rear|above|below|near(er|est)?|far(ther|thest)? side|this side|other side|toward|away)\b', re.I)
AXES = ('X', 'Y', 'Z')
LOCK_RULE = 'Change only the marked part. If another part must change too, stop and say which and why.'


def _word(value, limit=80) -> str:
    """One name or short text as the panel sent it: a single line, so a name can never start a line of its own in the note."""
    return ' '.join(value.split())[:limit] if isinstance(value, str) else ''


def _words(values, limit=400) -> list[str]:
    return [word for word in (_word(value) for value in (values if isinstance(values, list) else [])[:limit]) if word]


def _triple(value, digits=3):
    if isinstance(value, (list, tuple)) and len(value) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e7 for v in value):
        return [round(float(v), digits) for v in value]
    return None


def _number(value):
    return round(float(value), 3) if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 1e7 else None


def check(raw) -> dict:
    """The view record of a message, checked: plain data only, small. {} when the panel sent none."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError('The view of a message is an object')
    camera = raw.get('camera') if isinstance(raw.get('camera'), dict) else {}
    out = {'workspace': _word(raw.get('workspace'), 40), 'tab': _word(raw.get('tab'), 40), 'hidden': _words(raw.get('hidden')),
           'section': [_word(row, 60) for row in (raw.get('section') if isinstance(raw.get('section'), list) else [])[:3] if _word(row, 60)],
           'marker': _word(raw.get('marker')), 'camera': {key: way for key in ('right', 'toward', 'up') if (way := _triple(camera.get(key)))}}
    return {key: value for key, value in out.items() if value}


def check_marks(raw) -> list[dict]:
    """The marks of a message, as `mark_words.describe` gave them to the panel, checked."""
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > MARKS:
        raise ValueError(f'Mark at most {MARKS} places in one message')
    out = []
    for row in raw:
        if not isinstance(row, dict) or row.get('shape') not in SHAPES or not _triple(row.get('centre_mm')):
            raise ValueError('A mark is a spot, a circle, a line or an arrow, and says where it is')
        part = _word(row.get('part'))
        if row.get('only') is True and not re.fullmatch(r'[A-Za-z_]\w*', part):
            raise ValueError('A mark that limits the change names its part')
        edges = [{'name': _word(edge.get('name'), 60), 'mm': _number(edge.get('mm'))} for edge in (row.get('edges') if isinstance(row.get('edges'), list) else [])[:2] if isinstance(edge, dict)]
        out.append({'shape': row['shape'], 'part': part, 'face': _word(row.get('face')), 'about': _word(row.get('about')), 'centre_mm': _triple(row['centre_mm']),
                    'direction': _triple(row.get('direction'), 4), 'across_mm': _number(row.get('across_mm')), 'length_mm': _number(row.get('length_mm')),
                    'way': _word(row.get('way'), 40), 'ends_mm': [end for end in (_triple(v) for v in (row.get('ends_mm') if isinstance(row.get('ends_mm'), list) else [])[:2]) if end],
                    'edges': [edge for edge in edges if edge['name'] and edge['mm'] is not None], 'only': row.get('only') is True, 'feature': row.get('feature') is True, 'body': _word(row.get('body'), 200)})
    return out


def allowed(marks) -> list[dict]:
    """The parts the change may touch: those of the marks that say "change only this" (harness/change_only.py named); [] when nothing is limited."""
    out = []
    for row in marks or []:
        part = {'name': row['part'], 'feature': row['feature']}
        if row['only'] and part not in out:
            out.append(part)
    return out


def _few(names) -> str:
    return ', '.join(names[:NAMES]) + (f' and {len(names) - NAMES} more' if len(names) > NAMES else '')


def _at(point) -> str:
    return '(' + ', '.join(f'{round(v, 1):g}' for v in point) + ') mm'


def _axis(way) -> str:
    k = max(range(3), key=lambda i: abs(way[i]))
    return ('-' if way[k] < 0 else '+') + AXES[k]


def on_screen(camera: dict, question: str) -> str:
    """'on screen, right is +Y, toward you is -X': only for a message that says such a word."""
    if not camera or not SIDES.search(question or ''):
        return ''
    said = [f'{word} is {_axis(camera[key])}' for key, word in (('right', 'right'), ('up', 'up'), ('toward', 'toward you')) if key in camera]
    return 'on screen, ' + ', '.join(said) if said else ''


def pick_line(pick: dict) -> str:
    solid, words = pick.get('solid') or '', ', '.join(pick.get('named_by') or [])
    name = pick.get('face') or (f'{solid}[{words}]' if solid and words else f'of {pick["feature"]}' if pick.get('feature') else '')
    about = pick.get('about') or ''
    where = pick['point_as_mt'] if pick.get('point_as_mt') and pick.get('direction') else _at(pick['point_mm']) if pick.get('point_mm') else ''
    return f'{pick["kind"]}' + (f' {name}' if name else '') + (f' ({about})' if about else '') + (f', picked at {where}' if where else '')


def mark_lines(marks: list[dict]) -> list[str]:
    lines = []
    for number, mark in enumerate(marks, 1):
        on = mark['face'] or mark['part'] or 'the model'
        size = f', {mark["across_mm"]:g} mm across' if mark['shape'] == 'circle' and mark['across_mm'] else f', {mark["length_mm"]:g} mm long' if mark['shape'] in ('line', 'arrow') and mark['length_mm'] else ''
        if mark['shape'] == 'line' and len(mark['ends_mm']) == 2:
            place = f'from {_at(mark["ends_mm"][0])} to {_at(mark["ends_mm"][1])}'
        else:
            place = {'circle': 'centre at', 'arrow': 'its tip at', 'line': 'middle at'}.get(mark['shape'], 'at') + ' ' + _at(mark['centre_mm'])
        lines.append(f'[mark {number}] {mark["shape"]} on {on}' + (f' ({mark["about"]})' if mark['about'] else '') + f', {place}{size}' + (f', pointing {mark["way"]}' if mark['shape'] == 'arrow' and mark['way'] else ''))
        if mark['edges']:
            lines.append(', '.join(f'{edge["name"]} {edge["mm"]:g} mm away' for edge in mark['edges']))
    only = allowed(marks)
    if only:
        lines += ['change only: ' + ', '.join(('step ' if row['feature'] else '') + row['name'] for row in only), LOCK_RULE]
    return lines


def text(context: dict, question: str = '', *, elsewhere: bool = False) -> str:
    """The note of one message, from the turn's context (`view`, `pick`, `marks`, `selected_symbols`, `mentions`, `source_path`). `elsewhere`: the work
    goes on in another file, so the note says which file it is about."""
    view, pick, marks = context.get('view') or {}, context.get('pick') or {}, context.get('marks') or []
    path = str(context.get('source_path') or '')
    head = ['[view]', *([f'file={path.rsplit("/", 1)[-1]}'] if path else []), *([f'workspace={view["workspace"]}'] if view.get('workspace') else []), *([f'tab={view["tab"]}'] if view.get('tab') else [])]
    chosen = [str(name) for name in context.get('selected_symbols') or []] or [str(context.get('selected_symbol') or '')]
    chosen = [re.sub(r'^(geometry|algorithm|steps)\.', '', name) for name in chosen if name]
    selected = '; '.join([*([pick_line(pick)] if pick else []), *([_few(chosen)] if chosen else [])])
    said = [' '.join(head)] if view else []
    if selected:
        said.append(f'selected: {selected}')
    if pick and pick.get('kind') in ('edge', 'corner') and pick.get('point_as_mt'):
        said.append(f'to round or chamfer only that {pick["kind"]}, keep selector "all" and set at = [{pick["point_as_mt"]}]')
    if context.get('open_document'):
        said.append(f'open document: {_word(context["open_document"], 200)}')
    if view.get('hidden'):
        said.append(f'hidden: {_few(view["hidden"])}')
    if view.get('section'):
        said.append(f'section: {", ".join(view["section"])}')
    if view.get('marker'):
        said.append(f'rolled back to: {view["marker"]} (the steps after it are not built)')
    side = on_screen(view.get('camera') or {}, question)
    if side:
        said.append(side)
    said += mark_lines(marks)
    said += [str(line) for line in context.get('mentions') or []]
    if said and elsewhere:
        said.insert(0, f'These are in {path or "the file that was open"}, not in the file you work in.')
    return '\n'.join(said)[:MAX_CHARS]


def with_note(question: str, note: str) -> str:
    return f'{question}\n\n{note}' if note else question
