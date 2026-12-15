"""What stands in a document's figure: a picture file beside the document, or a sketch written in MT whose named sizes are the letters of a table.

    figure F-1 "Flange screw" from "Figures/FlangeScrew.mt";
    table T-1 "Sizes" (Screw = M6, M8) -> "A [mm]", "B [mm]" from "#F-1" { ... }

A sketch figure is an ordinary MT model with one sketch. A dimension whose value is one of the model's parameters (`screw.dimensions = [inputs.A, ...]`) is printed with the name of that parameter, A; any other
dimension is printed as its value. So the letter in the figure is a name in a file and not ink, and `letters` can say which letters no table explains and which the figure does not show.
A point named `item_1` is printed as a numbered ring, with a line to the point `item_1_at` when there is one (the sketch language has no label of its own).

    show(root, path, anchor)   {'kind': 'sketch', 'svg', 'letters', 'unexplained', 'undrawn'} or {'kind': 'picture', 'file'}
    picture(root, path, anchor)   the bytes of a picture file and their type
"""
from __future__ import annotations

import json
import math
import re
from html import escape
from pathlib import Path

from mtstudio.documents import library
from mtstudio.documents.parser import parse_document

PICTURES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml'}
WIDE, TALL, FONT = 430, 300, 13      # the largest a sketch is drawn, and the height of its letters, in points of the page
MM = {'mm': 1.0, 'cm': 10.0, 'm': 1000.0, 'in': 25.4, 'ft': 304.8}
LENGTH = re.compile(r'(-?[\d.]+)\s*(mm|cm|m|in|ft)$')


def _file(root: Path, relative: str, anchor: str) -> tuple[Path, dict]:
    document = library.safe_path(root, relative)
    parsed = parse_document(document.read_text(encoding='utf-8-sig'))
    unit = next((row for row in parsed['units'] if row['kind'] == 'figure' and row['anchor'] == anchor), None)
    if unit is None:
        raise ValueError(f'The document has no figure {anchor}.')
    if not unit.get('from'):
        raise ValueError(f'Figure {anchor} does not say which file it is in.')
    if '(' in unit['from']:
        raise ValueError(f"The figure comes from {unit['from']}, which the page does not draw yet.")
    parts = Path(relative).parts
    home = (Path(root).resolve() / Path(*parts[:2 if parts[0] == library.USER else 1])).resolve()      # the document's project, or the shared Standards
    path = (document.parent / unit['from']).resolve()
    if '\\' in unit['from'] or not path.is_relative_to(home):
        raise ValueError(f'Figure {anchor} names a file outside its project.')
    if path.suffix.lower() not in {*PICTURES, '.mt'}:
        raise ValueError(f'{path.suffix or "This kind of file"} is not shown as a figure.')
    if not path.is_file():
        raise ValueError(f"The file {unit['from']} is missing.")
    return path, parsed


def picture(root: Path, relative: str, anchor: str) -> dict:
    path, _ = _file(root, relative, anchor)
    if path.suffix.lower() not in PICTURES:
        raise ValueError(f'Figure {anchor} is a sketch, not a picture.')
    return {'type': PICTURES[path.suffix.lower()], 'data': path.read_bytes()}


def show(root: Path, relative: str, anchor: str) -> dict:
    path, parsed = _file(root, relative, anchor)
    if path.suffix.lower() in PICTURES:
        return {'kind': 'picture', 'file': path.name}
    drawn = draw(path.read_text(encoding='utf-8-sig'))
    return {'kind': 'sketch', **drawn, **explained(parsed, anchor, drawn['letters'])}


def explained(parsed: dict, anchor: str, letters: list[str]) -> dict:
    """The letters of a figure against the tables that say they come from it (`from "#F-1"`): a letter is a column, or the first cell of a row."""
    tables = [unit for unit in parsed['units'] if unit['kind'] == 'table' and unit.get('from') == f'#{anchor}']
    columns = {name for table in tables for name in table.get('column_names') or []}
    firsts = {str(row['cells'][0].get('text') or '') for table in tables for row in table['rows'] if row['cells']}
    return {'unexplained': [letter for letter in letters if letter not in columns | firsts] if tables else [],
            'undrawn': sorted(name for name in columns if re.fullmatch(r'[A-Z]\d?', name) and name not in letters)}


# ----- a sketch as a picture -----

def _model(source: str) -> tuple[list[str], list[tuple[float, str]]]:
    """The sketch's statements, and for each of its sizes the value in metres and the words printed for it."""
    entities = re.findall(r'\.entities\s*=\s*(\[.*?\])\s*;', source, re.S)
    if len(entities) != 1:
        raise ValueError('A figure is a model with one sketch.')
    named = {}
    for name, rest in re.findall(r'\bparameter\s+Length\s+(\w+)\b([^;]*);', source):
        found = re.search(r'default\s+(-?[\d.]+)\s*(mm|cm|m|in|ft)\b', rest)
        if found:
            named[name] = float(found.group(1)) * MM[found.group(2)]
    sizes = []
    given = re.search(r'\.dimensions\s*=\s*\[(.*?)\]\s*;', source, re.S)
    for text in filter(None, (part.strip() for part in (given.group(1) if given else '').split(','))):
        name, plain = text.removeprefix('inputs.'), LENGTH.fullmatch(text)
        if name in named:
            sizes.append((named[name] / 1000, name))
        elif plain:
            sizes.append((float(plain.group(1)) * MM[plain.group(2)] / 1000, f'{float(plain.group(1)):g}'))
        else:
            raise ValueError(f'The size {text!r} of the figure is neither a length nor one of its parameters.')
    return json.loads(entities[0]), sizes


def draw(source: str) -> dict:
    from mtstudio.kernel.sketch import editor_state, parse
    entities, sizes = _model(source)
    state = editor_state(entities, [value for value, _ in sizes])
    if not state['solved']:
        raise ValueError('The sketch of the figure does not solve: ' + '; '.join(state['failed'][:2]))
    points, radii = dict(state['points']), state['radii']
    points.update({name: points[kept] for name, kept in parse(entities, [value for value, _ in sizes])['aliases'].items() if kept in points})   # a corner drawn on another point goes by both names
    edges = {name: line for name, line in state['samples'].items() if name not in state['infinite']}
    centres = {words[1]: points[words[2]] for words in map(str.split, entities) if words[0] in {'circle', 'arc'} and words[2] in points}
    dims = []
    for statement in entities:
        words = statement.split()
        if words[0] == 'dim' and words[1] in {'dx', 'dy', 'distance', 'diameter', 'radius'}:
            dims.append(_dimension(words, points, centres, radii, sizes))
    letters = list(dict.fromkeys(row['text'] for row in dims if row['letter']))
    rings = [(name[5:], points[name], points.get(f'{name}_at')) for name in points if re.fullmatch(r'item_\d+', name)]
    seen = [p for line in edges.values() for p in line] + [p for row in dims for p in row['reach']] + [p for _, *ends in rings for p in ends if p]
    left, right = min(p[0] for p in seen), max(p[0] for p in seen)
    low, high = min(p[1] for p in seen), max(p[1] for p in seen)
    scale, edge = min(WIDE / ((right - left) or 1e-9), TALL / ((high - low) or 1e-9)), 26
    at = lambda p: (round((p[0] - left) * scale + edge, 2), round((high - p[1]) * scale + edge, 2))   # noqa: E731
    out = []
    for name, line in edges.items():
        path = ' '.join(f'{x},{y}' for x, y in map(at, line))
        out.append(f'<polyline class="{"fig-thin" if name in state["construction"] else "fig-edge"}" points="{path}"/>')
    out += [_drawn(row, at) for row in dims]
    for number, place, target in rings:
        x, y = at(place)
        if target:
            tx, ty = at(target)
            away = math.hypot(tx - x, ty - y) or 1
            out.append(f'<line class="fig-line" x1="{x + (tx - x) * 11 / away:.2f}" y1="{y + (ty - y) * 11 / away:.2f}" x2="{tx}" y2="{ty}"/><circle class="fig-dot" cx="{tx}" cy="{ty}" r="2"/>')
        out.append(f'<g class="fig-letter" data-letter="{number}"><circle cx="{x}" cy="{y}" r="11"/><text x="{x}" y="{y + FONT * .35:.2f}">{number}</text></g>')
        letters.append(number)
    width, height = (right - left) * scale + 2 * edge, (high - low) * scale + 2 * edge
    return {'svg': f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" height="{height:.0f}">{"".join(out)}</svg>', 'letters': letters}


def _dimension(words: list[str], points: dict, centres: dict, radii: dict, sizes: list) -> dict:
    """Where a size is drawn: its two arrow ends, where its thin lines start, and its words. `at DU DV` in the statement says how far from the middle it stands."""
    index = next((int(word[1:]) for word in words if re.fullmatch(r'#\d+', word)), None)
    written = next((word for word in words[3:] if LENGTH.fullmatch(word)), '')
    text, letter = (sizes[index][1], not re.fullmatch(r'-?[\d.]+', sizes[index][1])) if index is not None else (LENGTH.fullmatch(written).group(1) if written else '', False)
    shift = [0.0, 0.0]
    if 'at' in words:
        for k, word in enumerate(words[words.index('at') + 1:][:2]):
            found = LENGTH.fullmatch(word)
            shift[k] = float(found.group(1)) * MM[found.group(2)] / 1000 if found else float(word)
    kind = words[1]
    if kind in {'diameter', 'radius'}:
        centre, radius = centres[words[2]], radii[words[2]]
        turn = math.atan2(shift[1], shift[0]) if any(shift) else math.radians(45)
        rim = (centre[0] + radius * math.cos(turn), centre[1] + radius * math.sin(turn))
        out = max(math.hypot(*shift), radius * 1.5)
        place = (centre[0] + out * math.cos(turn), centre[1] + out * math.sin(turn))
        mark = 'Ø' if kind == 'diameter' else 'R'
        return {'kind': 'leader', 'ends': (place, rim), 'from': (), 'reach': [place], 'text': text, 'shown': text if letter else mark + text, 'letter': letter}
    a, b = points[words[2]], points[words[3]]
    middle = ((a[0] + b[0]) / 2 + shift[0], (a[1] + b[1]) / 2 + shift[1])
    ends = ((a[0], middle[1]), (b[0], middle[1])) if kind == 'dx' else ((middle[0], a[1]), (middle[0], b[1])) if kind == 'dy' else ((a[0] + shift[0], a[1] + shift[1]), (b[0] + shift[0], b[1] + shift[1]))
    return {'kind': 'size', 'ends': ends, 'from': (a, b), 'reach': [*ends, middle], 'text': text, 'shown': text, 'letter': letter}


def _drawn(row: dict, at) -> str:
    (x1, y1), (x2, y2) = map(at, row['ends'])
    parts = []
    for start, (x, y) in zip(row['from'], ((x1, y1), (x2, y2))):
        sx, sy = at(start)
        if math.hypot(x - sx, y - sy) > 3:
            parts.append(f'<line class="fig-thin" x1="{sx}" y1="{sy}" x2="{x}" y2="{y}"/>')
    parts.append(f'<line class="fig-line" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>')
    away = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / away, (y2 - y1) / away
    tips = [(x2, y2, 1)] + ([(x1, y1, -1)] if row['kind'] == 'size' else [])
    inside = 1 if away > 22 or row['kind'] == 'leader' else -1      # a short size has its arrows outside
    for x, y, way in tips:
        bx, by = x - ux * 7 * way * inside, y - uy * 7 * way * inside
        parts.append(f'<path class="fig-tip" d="M{x} {y}L{bx - uy * 2.4:.2f} {by + ux * 2.4:.2f}L{bx + uy * 2.4:.2f} {by - ux * 2.4:.2f}Z"/>')
    tx, ty = ((x1 + x2) / 2, (y1 + y2) / 2) if row['kind'] == 'size' else (x1, y1)
    words = escape(row['shown'])
    wide = len(row['shown']) * FONT * .62 + 6
    if inside < 0:      # no room between the arrows: the words stand beside a short upright size, and above a short level one
        tx, ty = (tx + wide / 2 + 5, ty) if abs(uy) > abs(ux) else (tx, ty - FONT)
    name = f' data-letter="{escape(row["text"], quote=True)}"' if row['letter'] else ''
    return f'<g class="fig-letter"{name}>{"".join(parts)}<rect class="fig-back" x="{tx - wide / 2:.2f}" y="{ty - FONT * .65:.2f}" width="{wide:.2f}" height="{FONT * 1.3:.2f}"/><text x="{tx:.2f}" y="{ty + FONT * .35:.2f}">{words}</text></g>'
