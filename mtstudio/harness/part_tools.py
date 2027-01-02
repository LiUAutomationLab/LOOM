"""One-step tools for building a part: a sketch on a plane, an extrude, a loft through sections, a part cut from the form, a cut, a join, an offset plane.

Each is a short, fixed sequence of the same Studio commands `draft.insert` runs (so a person reviews the same edit script, and the
compiler checks every step), packaged so a model makes one call where it used to chain three and name every wire itself. They exist
because of the create benchmark: llama3.1:8b passed 0 of 20 Level 1 parts, failing on how to call the tools (wrong argument names,
missing planes and points, inputs set on modules it never made), not on the geometry. What a tool can work out, the model is not asked:

  * a standard plane (XY, XZ, YZ) is found in the draft or added, once;
  * an extrude, cut or join takes its profile and plane from the sketch, and its body from the last body made, unless told otherwise;
  * a sketch is solved straight after it is added, and the answer says whether it closes and what is left free.

All are `propose` tools on the open draft, like the draft tools; nothing is saved.
"""
from __future__ import annotations

import json
import re

from mtstudio.harness import draft_tools, model_lints  # noqa: F401  (draft tools and sketch.solve register themselves)
from mtstudio.harness.draft_tools import _draft, _insert
from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source
from mtstudio.studio.project_places import is_part_class

STANDARD = {'XY': 'plane_xy', 'XZ': 'plane_xz', 'YZ': 'plane_yz'}
WAYS = ('normal', 'reverse', 'both')


def _modules(context) -> list[dict]:
    return [row for row in _draft(context).modules if row.get('class')]


def _module(context, name: str) -> dict | None:
    return next((row for row in _modules(context) if row['name'] == name), None)


def _free(context, name):
    """The name asked for, or the next free one (base_sketch_2) when the draft has it already: a fix round reuses names, and a refusal
    cost the create bench's 1.1 its whole fix (2026-12-07). The tool's answer names what was made."""
    if not name or _module(context, name) is None:
        return name
    count = 2
    while _module(context, f'{name}_{count}') is not None:
        count += 1
    return f'{name}_{count}'


def _added(context, before: set) -> str:
    """The module the last insert made: the one name that was not there before."""
    new = [row['name'] for row in _modules(context) if row['name'] not in before]
    return new[-1] if new else ''


def _short(row: dict) -> str:
    return str(row.get('class', '')).rsplit('.', 1)[-1]


def _plane_ref(context, plane: str) -> str:
    """An MT reference to a plane: XY/XZ/YZ (found or added as a StandardPlane), a plane module's name, or a reference as written."""
    text = str(plane or '').strip()
    key = re.sub(r'(?i)^(origin\.|plane[ _]?)', '', text).upper()
    if key in STANDARD:
        source_text = _draft(context).source
        for row in _modules(context):   # an existing standard plane of that orientation
            if _short(row) == 'StandardPlane' and re.search(rf'\b{re.escape(row["name"])}\.orientation\s*=\s*"{key}"', source_text):
                return row['name'] + '.plane'
        before = {row['name'] for row in _modules(context)}
        name = STANDARD[key] if not _module(context, STANDARD[key]) else ''
        _insert(context, 'Geometry.Planes.StandardPlane', {'orientation': f'"{key}"'}, name, None)
        return _added(context, before) + '.plane'
    row = _module(context, text)
    if row is not None:   # a module named as the plane: its plane output
        return text + '.plane'
    if '.' in text:
        return text
    planes = ', '.join(row['name'] for row in _modules(context) if 'Plane' in _short(row) or _short(row) == 'Sketch')
    raise ToolError(f'There is no plane {plane!r}.', hint=f'Use XY, XZ or YZ, or a plane module of the draft: {planes or "none yet"}. Make an offset plane with part_offset_plane.')


def _sketch(context, name: str) -> dict:
    row = _module(context, name)
    if row is None or _short(row) != 'Sketch':
        sketches = ', '.join(row['name'] for row in _modules(context) if _short(row) == 'Sketch') or 'none yet'
        raise ToolError(f'There is no sketch called {name!r}.', hint=f'Sketches: {sketches}. Make one with part_sketch.')
    return row


def _last_body(context, skip: str = '') -> str:
    """The body as it is now: the last one shown. Any step that gives a solid counts (a trim, a loft, the outer form a part is cut from), not only the
    steps these tools make: a first cut in a planned form was told there is no body (2026-12-17)."""
    from mtstudio.studio.studio_commands import _exposed_names
    bodies = [name for name in _bodies(context) if name != skip]
    if not bodies:
        raise ToolError('The draft has no body yet.', hint='Make one first with part_extrude.')
    shown = _exposed_names(_draft(context).source)
    return next((name for name in reversed(bodies) if name in shown), bodies[-1])


def _solid_of(context, name: str) -> str:
    """The reference to a step's solid: `.solid` for a library class, the output's own name for a part file (mouseForm.body)."""
    item, _ = context.get('library').resolve((_module(context, name) or {}).get('class') or '')
    ports = [port['name'] for port in (item.outputs if item is not None else []) if str(port.get('type', '')).replace(' ', '') == 'Solid']
    return f'{name}.{"solid" if "solid" in ports or not ports else ports[0]}'


def _list_of(context, name: str) -> str:
    """The output that holds a step's bodies when it gives several and no single one (a pattern of bodies: `solids`), else ''."""
    item, _ = context.get('library').resolve((_module(context, name) or {}).get('class') or '')
    types = {port['name']: str(port.get('type', '')).replace(' ', '') for port in (item.outputs if item is not None else [])}
    return '' if 'Solid' in types.values() else next((port for port, kind in types.items() if kind == 'List<Solid>'), '')


def _report(context, made: str, extra: dict | None = None) -> dict:
    draft = _draft(context)
    data = {'made': made, 'modules': [row['name'] + ': ' + _short(row) for row in _modules(context)], **(extra or {})}
    return result(data, [source('model', draft.source_path)])


def _wandered(context, sketch: str, points: dict) -> list[str]:
    """The points the solver put over 2 mm from where their statement writes them, with both places in millimetres."""
    from mtstudio.kernel.sketch import _split
    written = {}
    for text in re.findall(r'"([^"]*)"', str((_module(context, sketch) or {}).get('bindings', {}).get('entities') or '')):
        words = _split(text)
        places = [re.fullmatch(r'(-?\d*\.?\d+)(mm)?', word) for word in words[2:4]]
        if words[:1] == ['point'] and len(words) == 4 and all(places) and words[1] in points:
            written[words[1]] = tuple(float(found[1]) * (1 if found[2] else 1000) for found in places)
    now = {name: tuple(value * 1000 for value in points[name][:2]) for name in written}
    return [f'{name} from {written[name][0]:g}, {written[name][1]:g} to {now[name][0]:.1f}, {now[name][1]:.1f} mm' for name in written
            if ((now[name][0] - written[name][0]) ** 2 + (now[name][1] - written[name][1]) ** 2) ** 0.5 > 2]


def _solve_note(context, sketch: str) -> dict:
    """The sketch's own check, straight after it is added: does it solve, does it close, what is left free."""
    try:
        data = model_lints._sketch_tool(context, sketch=sketch, source_path=_draft(context).source_path)['data']
    except ToolError as error:
        return {'solved': False, 'message': str(error)}
    except Exception as error:   # noqa: BLE001  (the sketch is in the draft already: "part.sketch failed" made an agent draw it five times, 2026-12-17)
        return {'solved': 'not known', 'message': f'The sketch was added. Its own check stopped on a fault of LOOM ({type(error).__name__}: {error}), not of the sketch.'}
    keep = {key: data.get(key) for key in ('solved', 'closed', 'dof', 'message') if key in data}
    if not keep.get('message'):
        keep.pop('message', None)
    free = keep.pop('dof', 0)
    gone = _wandered(context, sketch, data.get('points') or {}) if free else []
    if gone:      # five sizes free, and the arcs 100 mm from where they were written, while the answer said "placed by coordinates" (four-arc pad, 2026-12-23)
        keep['moved'] = (f'The rules moved {len(gone)} point{"" if len(gone) == 1 else "s"} away from where you wrote them ({"; ".join(gone[:4])}), and {free} size{"" if free == 1 else "s"} '
                         'still free, so check that this is the shape and size asked for. Hold it: put centres on an axis (online NAME H), mirror pairs (symmetric A B V), equal arcs (equal a b), '
                         'and a dim for each size asked for (dim dx A B size). Write the points nearer to where they belong, and change this sketch with draft_set_input.')
    elif free:      # not a list of "loose" points: they stand where their coordinates put them, and the list read as a fault (bug 20261213-ad63fbf0)
        keep['placed'] = 'by coordinates: every point is drawn where its statement puts it. Add rules or dimensions only if a size must follow another (sketch_solve lists what is free).'
    if data.get('closed') is False:
        keep['advice'] = 'The outline does not close, so it cannot be extruded: check that each line starts where the last one ended.'
    return keep


# Which way a sketch's u and v run in the part, and which way the kernel extrudes from it (measured: tests/test_harness_part_tools.py).
# XZ extrudes towards -y (u x v); class_schema.STANDARD_NORMALS says +y but uses only the axis, not the sign.
# qwen3.8 took XY's normal for +y and blamed the extrude for a block drawn on the wrong side of y (create bench 1.1, 2026-12-08).
PLANE_AXES = {'XY': 'sketch u runs along +x and v along +y; the normal is +z (extrude way normal goes +z, reverse goes -z)',
              'XZ': 'sketch u runs along +x and v along +z; the normal is -y (extrude way normal goes -y, reverse goes +y)',
              'YZ': 'sketch u runs along +y and v along +z; the normal is +x (extrude way normal goes +x, reverse goes -x)'}


def _orientation(context, ref: str, depth: int = 0) -> str | None:
    """XY, XZ or YZ for a plane reference that is a standard plane or an offset of one; None otherwise."""
    name = ref.split('.', 1)[0]
    row = _module(context, name)
    if row is None or depth > 8:
        return None
    text = _draft(context).source
    if _short(row) == 'StandardPlane':
        found = re.search(rf'\b{re.escape(name)}\.orientation\s*=\s*"(XY|XZ|YZ)"', text)
        return found.group(1) if found else 'XY'
    if _short(row) == 'OffsetPlane':
        found = re.search(rf'\b{re.escape(name)}\.plane\s*=\s*([A-Za-z_]\w*)\.plane\b', text)
        return _orientation(context, found.group(1), depth + 1) if found else None
    return None


def _axes(context, ref: str) -> dict:
    orientation = _orientation(context, ref)
    return {'axes': f'{orientation} plane: {PLANE_AXES[orientation]}'} if orientation else {}


def _spans(context) -> dict:
    """Where the part is now, in millimetres, so a body on the wrong side shows at once (the box of every model output)."""
    from mtstudio.harness import part_grade
    try:
        box = [value * 1000 for value in part_grade._box(_draft_solids(context))]
    except Exception:   # noqa: BLE001  (no solid yet, or a build error the answer reports elsewhere)
        return {}
    spans = {'part_spans_mm': ', '.join(f'{axis} {box[i]:g} to {box[i + 3]:g}' for i, axis in enumerate('xyz'))}
    if max(box[i + 3] - box[i] for i in range(3)) > 2000:   # practice 3.4 (2026-12-10): "point p2 4 0" drew 4 m, the part came out 563750 times too big
        spans['units_note'] = ('The part is over 2 m across. Bare numbers in sketch statements are metres: write 4mm, not 4. '
                               'If millimetres were meant, redo the sketch with units on every size.')
    return spans


def _with_formulas(context, entities: list, sizes: list[str], dimensions=None) -> tuple[list[str], list[str]]:
    """Lengths written as sums of the part's sizes, put the way a sketch takes them: `circle rim c strut_d / 2` is drawn at what that comes to now
    and held by a dimension on a named size (rim_radius = strut_d / 2), so it follows strut_d. Every model writes it so at first, and was refused
    twice before it found the long way (landing gear, 2026-12-17). What cannot be read is left as it is, for the sketch to say what is wrong."""
    from mtstudio.harness import calc_tools
    from mtstudio.kernel.sketch import _split, length_text
    given, rows, out = calc_tools._draft_sizes(context), list(sizes), []
    known = dict(given)
    for row in rows:      # one at a time: a size that cannot be read must not take the others with it
        try:
            known = calc_tools.run_steps([row], known)[1]
        except calc_tools.CalcError as error:
            if 'a function or a constant' in str(error):
                raise ToolError(f'The size "{row}" cannot have that name: {row.partition("=")[0].strip()} is a number of its own in a sum.', hint='Give it another name, such as "reach", here and in the statements.') from error
    own = {row.partition('=')[0].strip() for row in rows}
    listed = _listed(dimensions)      # the sketch's dimensions list: `#0` is its first entry
    drawn = {words[1] for words in (_split(text) for text in entities) if len(words) > 1 and words[0] not in ('dim', 'ref')}

    def value(text: str, entries: bool = False):
        """What a sum comes to, in metres, or None when it is not one that names a size. entries: a #n of the dimensions list counts too (a
        point's place, which takes only a written number); where a size may stand, #n is the sketch's own and stays."""
        entry = re.fullmatch(r'([-+]?)#(\d+)', text)
        if entry:
            if not entries:
                return None
            if int(entry.group(2)) >= len(listed):
                return None
            try:
                found = calc_tools.run_steps([listed[int(entry.group(2))]], known)[0][0]['_value']
            except calc_tools.CalcError:
                return None
            return (-1 if entry.group(1) == '-' else 1) * float(found.si) if found.dim == calc_tools.LENGTH else None
        if not set(re.findall(r'(?<![\w.])(?:(?:parameters|inputs)\.)?[A-Za-z_]\w*', text)) & set(known) or text in drawn:
            return None
        try:
            found = calc_tools.run_steps([text], known)[0][0]['_value']
        except calc_tools.CalcError:
            return None
        return float(found.si) if found.dim == calc_tools.LENGTH else None

    def named(text: str, wish: str) -> str:
        """The name of the size that holds this sum: its own when it is one already, else a new one."""
        if text in own:
            return text
        name, number = wish, 2
        while name in known or name in drawn:
            name, number = f'{wish}_{number}', number + 1
        rows.append(f'{name} = {text}')
        own.add(name)
        known[name] = calc_tools.run_steps([text], known)[0][0]['_value']
        return name
    for text in entities:
        joined = re.sub(r'\s+([+-])\s+', r'\1', re.sub(r'\s*([*/])\s*', r'\1', text))
        words = _split(joined)
        inline = words[0] == 'rectangle' and len(words) == 7 and words[2] == 'centre' and any(re.fullmatch(r'[-+]?#\d+', word) for word in words[3:5])
        if inline:      # `rectangle v centre -#0 0mm #1 #2`: its centre as a point of its own, which takes the size as a point does (rerun, 2026-12-22)
            centre = f'{words[1]}_c'
            entities_at = [f'point {centre} {words[3]} {words[4]}']
            done, _ = _with_formulas(context, entities_at, [], dimensions)
            out += [*done, ' '.join([*words[:3], centre, *words[5:]])]
            continue
        if len(words) < 3 or all(value(word, words[0] in ('point', 'circle')) is None for word in words[2:]):
            out.append(text)
            continue
        kind, made, held = words[0], words[1], []
        if kind == 'circle' and (len(words) == 4 or len(words) == 5 and words[3] == 'dia'):
            size, measure = value(words[-1], True), 'diameter' if len(words) == 5 else 'radius'
            if size is not None and re.fullmatch(r'#\d+', words[-1]):      # `circle c p #0`: refused as a place for a written number (rerun, 2026-12-22)
                held.append(f'dim {measure} {made} {words[-1]}')
                words[3:] = [length_text(size / 2 if measure == 'diameter' else size)]
            elif size is not None:
                held.append(f'dim {measure} {made} {named(words[-1], f"{made}_{measure}")}')
                words[3:] = [length_text(size / 2 if measure == 'diameter' else size)]      # `dia` is a rule of its own, and would fight the dimension
        elif kind == 'point':
            for at, way in ((2, 'dx'), (3, 'dy')):
                size = value(words[at], True) if len(words) > at else None
                if size == 0:      # a point on the axis stays there at any size ("w*0"): a dimension of nothing is no dimension
                    words[at] = '0'
                elif size is not None and re.fullmatch(r'[-+]?#\d+', words[at]):   # `point p #0 0mm`: drawn there and held by the dimension itself; -#0 the other way
                    held.append(f'dim {way} {made} O {words[at].lstrip("-")}' if words[at].startswith('-') else f'dim {way} O {made} {words[at].lstrip("+")}')
                    words[at] = length_text(size)
                elif size is not None:
                    held.append(f'dim {way} O {made} {named(words[at], f"{made}_{way[1]}")}')
                    words[at] = length_text(size)
        else:
            rectangle = kind == 'rectangle' and len(words) >= 5 and 'rotated' not in words
            start = {3: 'width', 4: 'height'} if rectangle and words[2] != 'centre' else {4: 'width', 5: 'height'} if rectangle and len(words) == 6 else {}
            for at in range(2, len(words)):
                if value(words[at]) is not None:
                    words[at] = named(words[at], f'{made}_{start.get(at, "size")}')
        out += [' '.join(words), *held]
    return out, _read_only_by_statements(rows, out)


POWER = re.compile(r'(?P<base>(?<![\w.)])[A-Za-z_][\w.]*|\([^()]*\))\s*(?:\^|\*\*)\s*(?P<times>[2-4])(?![\w.])')


def without_powers(text: str) -> str:
    """R^2 and (a - b)^2 as the products MT reads. calc_evaluate takes ^, so a sum tried there was refused in a sketch's sizes (four-arc pad, 2026-12-23)."""
    def product(found):
        before = text[:found.start()].rstrip()
        if found['base'][0] == '(' and before and (before[-1].isalnum() or before[-1] == '_'):      # sin(a)^2: the call is the base, not its brackets
            return found[0]
        return '(' + ' * '.join([found['base']] * int(found['times'])) + ')'
    return POWER.sub(product, text)


def _listed(dimensions) -> list[str]:
    """A sketch's dimensions list as its entries: a list, or the MT text [inputs.a, 20 mm], or JSON text."""
    if isinstance(dimensions, str):
        text = dimensions.strip()
        try:
            found = json.loads(text)
            return [str(item) for item in found] if isinstance(found, list) else [text]
        except ValueError:
            return [item.strip() for item in text.strip('[]').split(',') if item.strip()]
    return [str(item) for item in dimensions or []]


def _read_only_by_statements(rows: list[str], entities: list[str]) -> list[str]:
    """The named sizes, with one that only other sizes read (w = inputs.body_w, nose_x = w * 0.4) written into them: the sketch warns of a size no statement uses."""
    said, left = ' '.join(entities), list(rows)
    for first in rows:
        name = first.partition('=')[0].strip()
        row = next(other for other in left if other.partition('=')[0].strip() == name)      # as it reads now: an earlier size may be written into it already.
        sum_ = row.partition('=')[2].strip()                                               # The first text was used, and pitch = bw / 13 left "Unknown MT symbol bw" in every size after it (a cutter blade, 2026-12-17)
        word = re.compile(rf'(?<![\w.]){re.escape(name)}(?!\w)')
        if word.search(said) or not any(word.search(other.partition('=')[2]) for other in left if other is not row and other != row):
            continue
        simple = re.fullmatch(r'[\w.]+', sum_)
        left = [other if other == row else f'{other.partition("=")[0].strip()} = {word.sub(lambda _: sum_ if simple else f"({sum_})", other.partition("=")[2].strip())}' for other in left]
        left.remove(next(other for other in left if other.partition('=')[0].strip() == name))
    return left


UNITS_APART = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?|\.\d+)\s+(mm|cm|deg)\b')      # "20 mm" is how people write it; a statement is split at spaces


def redrawn(context, bindings: dict, value) -> dict | None:
    """New statements for a sketch that is there, read as part_sketch reads them: sums of sizes become named sizes and dimensions. draft_set_input used to
    refuse the very line part_sketch had taken (a mouse, 2026-12-17). -> the inputs to write, or None when they are not a list of statements."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        return None
    given = str(bindings.get('sizes') or '').strip().strip('[]')
    rows = [row.strip() for row in re.split(r',\s*(?=[A-Za-z_]\w*\s*=)', given) if row.strip()]
    text = ' '.join([*value, str(bindings.get('dimensions') or '')])
    while True:      # a size the old statements had and nothing reads now goes with them
        kept = [row for row in rows if re.search(rf'(?<![\w.]){re.escape(row.partition("=")[0].strip())}\b', ' '.join([text, *(other.partition('=')[2] for other in rows if other is not row)]))]
        if len(kept) == len(rows):
            break
        rows = kept
    entities, sizes = _with_formulas(context, [UNITS_APART.sub(r'\1\2', item) for item in value], rows, bindings.get('dimensions'))
    return {'entities': entities, **({'sizes': f'[{", ".join(sizes)}]'} if sizes or given else {})}


ORIGIN_AGAIN = re.compile(r'\s*point\s+O\s+[+-]?0(\.0*)?\s*(mm|cm|m)?\s+[+-]?0(\.0*)?\s*(mm|cm|m)?(\s+fixed)?\s*')      # O is there already, at 0 0: saying it again changes nothing


CORNER_WORD = re.compile(r'\s+(round|chamfer)\s+(.+)$')


def _top_commas(text: str) -> list[str]:
    """A text cut at the commas that stand outside brackets: "max(a, b), 0" is two."""
    out, depth, start = [], 0, 0
    for at, letter in enumerate(text):
        depth += (letter == '(') - (letter == ')')
        if letter == ',' and depth == 0:
            out.append(text[start:at])
            start = at + 1
    return [piece.strip() for piece in [*out, text[start:]]]


def _corner_statements(corners, turn=None) -> list[str]:
    """The sketch statements of an outline given by its corners, in order round it: points, straight sides, roundings, and with `turn` its centre line. Each corner took
    a point, a side and two dimensions, and most of what an agent wrote for a watch was that (the rebuild, 2027-01-02)."""
    if isinstance(corners, str):
        corners = [line for line in re.split(r'[;\n]', corners) if line.strip()]
    rows, rounds, form = [], [], 'Each corner is "u, v", each a length or a sum of sizes, such as corners=["0, 0", "length, 0", "length, height - 2 mm round 3 mm", "0, height"].'
    for number, corner in enumerate(corners, 1):
        text = ', '.join(str(value) for value in corner) if isinstance(corner, (list, tuple)) else str(corner)
        text = re.sub(r'^\s*\((.*)\)\s*$', r'\1', text) if _top_commas(text)[1:] == [] else text
        ending = CORNER_WORD.search(text)
        place = _top_commas(text[:ending.start()] if ending else text)
        if len(place) != 2 or not all(place):
            raise ToolError(f'Corner {number} is {text!r}, which is not two places.', hint=form)
        bare = [value for value in (*place, *([ending[2]] if ending else [])) if re.fullmatch(r'[-+]?\d*\.?\d+', value.strip()) and float(value)]
        if bare:
            raise ToolError(f'Corner {number}, {text!r}, has {", ".join(bare)} without a unit.', hint='Write the unit on every number: 12 mm. Nothing was added.')
        u, v = (re.sub(r'\s+', '', value) for value in place)
        rows.append(f'point p{number} {u} {v}')
        if ending:
            rounds.append(f'{"fillet f" if ending[1] == "round" else "chamfer f"}{number} p{number} {re.sub(r"\s+", "", ending[2])}')
    count = len(corners)
    if count < 3:
        raise ToolError(f'An outline has three corners or more; this one has {count}.', hint=form)
    if rows[0].split()[2:] == rows[-1].split()[2:]:      # closed by naming the first again
        rows.pop()
        count -= 1
    rows += [f'line s{number} p{number} p{number % count + 1}' for number in range(1, count + 1)] + rounds
    way = str(turn or '').strip().lower()
    if way:
        if way not in ('u', 'v'):
            raise ToolError(f'turn is u or v, the sketch axis the outline is turned round; got {turn!r}.', hint='On XZ, turn="v" is the vertical z axis.')
        rows += ['point spin_end 0 10mm fixed' if way == 'v' else 'point spin_end 10mm 0 fixed', 'axis spin O spin_end']
    return rows


def _part_sketch(context, plane, entities=None, dimensions=None, name=None, sizes=None, offset=None, corners=None, turn=None):
    if isinstance(entities, str):   # one statement per line, as a model often writes them
        entities = [line.strip().rstrip(',') for line in entities.splitlines() if line.strip()]
    if corners:
        entities = [*_corner_statements(corners, turn), *(entities or [])]
    if isinstance(entities, list):
        entities = [item for item in entities if not ORIGIN_AGAIN.fullmatch(str(item))]
    if not isinstance(entities, list) or not entities:
        raise ToolError('part_sketch needs entities: a list of sketch statements.', hint='Example: ["point c 0 0", "rectangle r centre c 100mm 60mm", "circle hole c 10mm"]. See the part-modelling skill for the statements.')
    from mtstudio.kernel import sketch_grammar
    from mtstudio.kernel.sketch import _split
    entities = [UNITS_APART.sub(r'\1\2', str(item)) for item in entities]
    bare = [(str(item), found) for item in entities for found in [sketch_grammar.bare_lengths(_split(str(item)))] if found]
    if bare:   # practice 3.4 and 3.7 (2026-12-10): "point p2 4 0" meant 4 mm and drew 4 m; a length here always carries its unit
        said = '; '.join(f'"{text}" ({", ".join(values)})' for text, values in bare[:4])
        raise ToolError(f'Sizes without a unit: {said}. A bare number in a sketch is metres, so 4 is 4 m.',
                        hint='Write the unit on every size: point p2 4mm 0, circle h c 5mm, dim dx a b 20mm (1.2m if metres are meant). Nothing was added.')
    ref = _plane_ref(context, plane)
    rows = []
    if sizes:
        rows = [f'{key} = {value}' for key, value in sizes.items()] if isinstance(sizes, dict) else [str(row).strip() for row in (sizes if isinstance(sizes, list) else [sizes])]
        wrong = next((row for row in rows if not re.match(r'[A-Za-z_]\w*\s*=(?!=)\s*\S', row)), None)
        if wrong:
            raise ToolError(f'Each size is a name and a value, such as "width = 80 mm"; this one is {wrong!r}.', hint='Use dimensions for values without a name.')
    rows = [without_powers(row) for row in rows]
    entities, rows = _with_formulas(context, [str(item) for item in entities], rows, dimensions)
    bindings = {'plane': ref, 'entities': entities}
    offset = str(offset or '').strip()
    if offset and not re.fullmatch(r'[+-]?0*(\.0*)?\s*(mm|m|cm)?', offset):      # the sketch moved along its plane's normal: no offset plane of its own (NewModel9 review, 2026-12-22)
        bindings['offset'] = offset
    if dimensions:
        bindings['dimensions'] = dimensions if isinstance(dimensions, list) else [dimensions]
    if rows:
        bindings['sizes'] = f'[{", ".join(rows)}]'
    before = [row['name'] for row in _modules(context)]
    _insert(context, 'Geometry.Sketches.Sketch', bindings, _free(context, name), None)
    made = _added(context, before)
    drawn = (_module(context, made) or {}).get('bindings')
    twin = next((row['name'] for row in _modules(context) if row['name'] in before and _short(row) == 'Sketch' and drawn and row.get('bindings') == drawn), None)
    if twin and name in (None, '', twin):      # a second body may start from the same outline under a name of its own; without one, this is the call sent again after it had worked: the copy was deleted, and the run was stopped as going in circles (four-arc pad, twice, 2026-12-23)
        _draft(context).undo()
        user = next((row['name'] for row in _modules(context) if f'{twin}.' in str(row.get('bindings') or '')), '')
        state = _solve_note(context, twin)
        todo = (state.get('moved') or state.get('advice') or state.get('message') or (f'It is used by {user} already: measure the part and compare its sizes with the task.' if user else f'Go on with part_extrude sketch={twin}.'))
        raise ToolError(f'{twin} is this very sketch already, so nothing was added.', hint=f'{todo} To change the sketch, use draft_set_input on {twin}.entities.')
    rounds = _circles(context, entities, rows)
    said = ' '.join([*entities, *(row.partition('=')[2] for row in rows)])
    idle = [name for name in (row.partition('=')[0].strip() for row in rows) if not re.search(rf'(?<![\w.]){re.escape(name)}(?!\w)', said)]
    return _report(context, made, {'plane': ref, **_axes(context, ref), **({'circles': rounds} if rounds else {}),
                                    **({'unused_sizes': f'No statement uses {", ".join(idle)}, so it holds nothing: add a dim with it, such as "dim dx A B {idle[0]}".'} if idle else {}), 'sketch': _solve_note(context, made)})


def _circles(context, entities: list[str], rows: list[str]) -> str:
    """What each circle came out as, as a drawing says it. `circle h c 8mm` is a RADIUS: a whole mouse was drawn with screws twice as thick as meant, and no answer
    said so (2026-12-17)."""
    from mtstudio.harness import calc_tools
    from mtstudio.kernel.sketch import _split
    try:
        known = calc_tools.run_steps(rows, calc_tools._draft_sizes(context))[1]
    except calc_tools.CalcError:
        known = calc_tools._draft_sizes(context)
    found = {}
    for text in entities:
        words = _split(text)
        if words[:1] != ['circle'] or not (len(words) == 4 or len(words) == 5 and words[3] == 'dia'):
            continue
        try:
            size = calc_tools.run_steps([words[-1]], known)[0][0]['_value']
        except calc_tools.CalcError:
            continue
        if size.dim == calc_tools.LENGTH:
            across = f'{float(size.si) * 1000 * (1 if len(words) == 5 else 2):.4g} mm across'
            found.setdefault(across, []).append(words[1])
    return '; '.join(f'{", ".join(names)}: {across}' for across, names in found.items())


def _part_extrude(context, sketch, distance, way, name, onto=None):
    _sketch(context, sketch)
    way = (way or 'normal').lower()
    if way not in WAYS:
        raise ToolError(f'way is one of {", ".join(WAYS)}.', hint='normal: along the plane normal; reverse: the other way; both: half each way (the distance is the total).')
    before = {row['name'] for row in _modules(context)}
    bindings = {'profile': f'{sketch}.profile', 'plane': f'{sketch}.plane', 'distance': distance}
    if way == 'both':
        _insert(context, 'Geometry.Solids.ExtrudeSymmetric', bindings, _free(context, name), None)
    else:
        if way == 'reverse':
            bindings['flip'] = 'true'
        _insert(context, 'Geometry.Solids.ExtrudeClosedProfile', bindings, _free(context, name), None)
    made = _added(context, before)
    if onto:   # a boss onto a body in one step (SOLIDWORKS Extrude Boss, merged): the extrude joined to the part, a feature part_pattern repeats
        body = str(onto).strip().removesuffix('.solid').removesuffix('.body')
        if _module(context, body) is None:
            raise ToolError(f'There is no body {body!r} to extrude onto.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
        body = _finished_from(context, body) or body
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Boolean.BooleanUnion', {'target': _solid_of(context, body), 'tool': f'{made}.solid'}, _free(context, f'{made}_join'), None)
        joined = _added(context, before)
        return _report(context, joined, {'extruded': made, 'joined_onto': body, 'note': f'{joined} is the boss: part_pattern or part_mirror it by that name.',
                                         **_went(context, made), **_spans(context)})
    return _report(context, made, {**_went(context, made), **_spans(context)})


def _went(context, made: str) -> dict:
    """Where the new body is and which way it grew, in millimetres (practice 3.6 rerun, 2026-12-10: the boss went the wrong way, the
    part came out twice the volume, and the agent said it could not tell which way the extrude goes). Empty when it was not built."""
    try:
        draft = _draft(context)
        cached = context.state.get('evaluation')
        if not cached or cached[0] != draft.revision:
            cached = context.state['evaluation'] = (draft.revision, draft.context())
        meshes, _ = cached[1].built()
    except Exception:   # noqa: BLE001  (the build error is reported elsewhere)
        return {}
    shown = {made} | set(re.findall(rf'output\s+\w+\s+(\w+)\s+source\s+steps\.{re.escape(made)}\.', draft.source))      # a result that took an older output's name
    row = next((m for m in meshes or [] if isinstance(m, dict) and m.get('label') in shown and m.get('bounds')), None)
    if row is None:
        return {}
    box = [value * 1000 for value in row['bounds']]
    went = {'body_mm': ', '.join(f'{axis} {box[i]:.6g} to {box[i + 3]:.6g}' for i, axis in enumerate('xyz'))}
    vector = ((row.get('build') or {}).get('vector') or [])
    if len(vector) == 3 and any(abs(v) > 1e-12 for v in vector):
        axis = max(range(3), key=lambda i: abs(vector[i]))
        went['grew'] = f"towards {'+' if vector[axis] > 0 else '-'}{'xyz'[axis]} (way reverse grows the other way)"
    return went


def _finished_from(context, body: str) -> str:
    """The model output made from `body`: the body itself when it is shown, else the first shown module reached by following what reads it.
    A cut the part tools add goes at the end of the model, so a cut of a body that a later feature already read never reaches the part
    (create bench 1.4, 2026-12-07: the socket was cut from the union `part`, the output was the holes cut `partHoled` made from it, and the
    part did not change). '' when no output is made from it."""
    from mtstudio.studio.studio_commands import _exposed_names, _references, _rows
    source = _draft(context).source
    shown, rows = _exposed_names(source), _rows(source)
    seen, queue = {body}, [body]
    while queue:
        name = queue.pop(0)
        if name in shown:
            return name
        for reader in _references(source, name, rows):
            if reader in rows and reader not in seen:
                seen.add(reader)
                queue.append(reader)
    return ''


def _part_cut(context, sketch, depth, body, way, name):
    _sketch(context, sketch)
    body = str(body or _last_body(context)).removesuffix('.solid').removesuffix('.body')
    if _module(context, body) is None:
        raise ToolError(f'There is no body {body!r}.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
    asked, finished = body, _finished_from(context, body)
    if finished and finished != body:   # cut what the part is now, not a step it was made from
        body = finished
    before = {row['name'] for row in _modules(context)}
    bindings = {'solid': _solid_of(context, body), 'profile': f'{sketch}.profile', 'plane': f'{sketch}.plane'}
    if not depth or str(depth).strip().lower() in ('through', 'through all', 'all'):
        _insert(context, 'Geometry.Operations.ExtrudeCutThroughAll', bindings, _free(context, name), None)
    else:
        bindings['distance'] = depth
        if (way or 'normal').lower() == 'reverse':
            bindings['flip'] = 'true'
        elif (way or '').lower() == 'both':
            bindings['direction'] = 'both ways'
        _insert(context, 'Geometry.Operations.ExtrudeCut', bindings, _free(context, name), None)
    extra = {'cut_from': body}
    if body != asked:
        extra['note'] = (f'{asked} is not the finished part: {body} is made from it, so the cut went into {body}. '
                         f'A cut of {asked} itself would come after {body} and never reach the part.')
    return _report(context, _added(context, before), {**extra, **_spans(context)})


def _part_join(context, bodies, name):
    if isinstance(bodies, str):
        bodies = [part.strip() for part in re.split(r'[,\s]+', bodies) if part.strip()]
    bodies = [str(item).removesuffix('.solid').removesuffix('.body') for item in (bodies or [])]
    if len(bodies) < 2:
        raise ToolError('part_join needs at least two bodies.', hint='List them in order, the main body first: ["base", "boss"].')
    missing = [item for item in bodies if _module(context, item) is None]
    if missing:
        raise ToolError(f'There is no body {missing[0]!r}.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
    before = {row['name'] for row in _modules(context)}
    lists = [f'{item}.{port}' for item in bodies if (port := _list_of(context, item))]      # a pattern of bodies: all its copies are joined (the watch dial's minute ticks, 2027-01-02)
    single = [_solid_of(context, item) for item in bodies if not _list_of(context, item)] or [f'{lists[0]}[0]']
    unions = [{'target': single[0], 'tool': single[1], **({'tools': single[2:]} if len(single) > 2 else {})}] if len(single) > 1 else []
    unions += [{'target': single[0], 'tool': f'{many}[0]', 'tools': many} for many in lists]      # a union takes one list, so each pattern has a step of its own
    steps = len(_draft(context).script)
    try:
        for index, bindings in enumerate(unions):
            if index:
                bindings['target'] = f'{_added(context, before)}.solid'
            _insert(context, 'Geometry.Boolean.BooleanUnion', bindings, _free(context, name if index == len(unions) - 1 else None), None)
    except ToolError as error:
        while len(_draft(context).script) > steps:      # all of it or nothing
            _draft(context).undo()
        if re.search(r'do not (?:all )?touch', str(error)):      # separate by design (bricks with a fit gap, a lintel): a component, not a union
            raise ToolError(str(error), hint='If the gap is a mistake, move or lengthen a body so they touch. If they are separate pieces on purpose (a fit gap, '
                                             'bricks, boards), keep them separate and group them as one part: part_component(bodies=[...], name="wall").') from error
        raise
    return _report(context, _added(context, before), {'joined': bodies, **_spans(context)})


def _part_offset_plane(context, plane, distance, name):
    ref = _plane_ref(context, plane)
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Planes.OffsetPlane', {'plane': ref, 'distance': distance}, _free(context, name), None)
    return _report(context, _added(context, before), {'from': ref})


CONTINUITY = ('C0', 'C1', 'C2')


def _station(context, row, kind: str, index: int, base: str) -> tuple[str, dict]:
    """One section or rail of part_loft: its plane (a standard plane, a plane module, or either moved along its normal by offset) and its sketch."""
    if isinstance(row, str):
        try:
            row = json.loads(row)
        except ValueError:
            raise ToolError(f'Each {kind} is an object with plane, offset and entities, not {row[:60]!r}.',
                            hint='{"plane": "XY", "offset": "20 mm", "entities": ["point c 0 0", "ellipse e c 30mm 20mm"]}') from None
    if not isinstance(row, dict) or not row.get('entities'):
        raise ToolError(f'{kind.capitalize()} {index + 1} has no entities.', hint='Each one: {"plane": "XY", "offset": "20 mm", "entities": [...]}')
    plane = str(row.get('plane') or 'XY')
    offset = str(row.get('offset') or row.get('at') or '').strip()
    ref = _plane_ref(context, plane)
    # the offset goes on the sketch itself: 13 sections were 13 sketches and 12 offset planes that differed only in distance (NewModel9 review, 2026-12-22)
    answer = _part_sketch(context, ref, row['entities'], row.get('dimensions'), _free(context, f'{base}_{kind}{index + 1}'), row.get('sizes'), offset)
    return answer['data']['made'], answer['data']['sketch']


def _part_loft(context, sections, rails=None, continuity='C2', fit='stretch', name='', onto=None):
    """Sections and rails in one call: each sketch on its plane, then one smooth loft through them (GuidedLoft). The mouse form took 73 calls
    of sketches, planes and draft inserts (surfacing audit, 2026-12-17)."""
    if isinstance(sections, str):
        try:
            sections = json.loads(sections)
        except ValueError:
            sections = None
    if not isinstance(sections, list) or len(sections) < 2:
        raise ToolError('part_loft needs two or more sections.', hint='sections=[{"plane": "XY", "entities": [...]}, {"plane": "XY", "offset": "40 mm", "entities": [...]}]')
    continuity = str(continuity or 'C2').upper()
    if continuity not in CONTINUITY:
        raise ToolError('continuity is C0, C1 or C2.', hint='C2 (the default) is smoothest through the sections.')
    fit = str(fit or 'stretch').lower()
    if fit not in ('stretch', 'scale'):
        raise ToolError('fit is stretch or scale.', hint='stretch pulls each part of a section toward the rail nearest it; scale grows the whole section evenly.')
    base = re.sub(r'\W', '_', str(name or 'loft')) or 'loft'
    made_sections, open_ = [], []
    for index, row in enumerate(sections):
        sketch, check = _station(context, row, 'section', index, base)
        made_sections.append(sketch)
        if check.get('closed') is False:
            open_.append(sketch)
    if isinstance(rails, str):
        try:
            rails = json.loads(rails) if rails.strip() else []
        except ValueError:
            rails = None
    made_rails = [_station(context, row, 'rail', index, base)[0] for index, row in enumerate(rails or [])]
    if open_:
        return _report(context, '', {'sections': made_sections, 'rails': made_rails, 'loft': 'not made',
                                     'advice': f'{", ".join(open_)} does not close, so nothing was lofted. Fix the sketch (draft_set_input on its entities), then loft the sketches with draft_insert Geometry.Solids.GuidedLoft.'})
    bindings = {'profiles': [f'{sketch}.profile' for sketch in made_sections], 'continuity': f'"{continuity}"', 'fit': f'"{fit}"'}
    if made_rails:
        bindings['guides'] = [f'{rail}.path' for rail in made_rails]
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Solids.GuidedLoft', bindings, _free(context, base), None)
    made = _added(context, before)
    extra = {'sections': made_sections, 'rails': made_rails}
    if onto:
        body = str(onto).strip().removesuffix('.solid').removesuffix('.body')
        if _module(context, body) is None:
            raise ToolError(f'There is no body {body!r} to join the loft onto.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
        body = _finished_from(context, body) or body
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Boolean.BooleanUnion', {'target': _solid_of(context, body), 'tool': f'{made}.solid'}, _free(context, f'{made}_join'), None)
        extra['lofted'], extra['joined_onto'], made = made, body, _added(context, before)
    return _report(context, made, {**extra, **_went(context, extra.get('lofted', made)), **_spans(context)})


ZERO = re.compile(r'[+-]?0*(\.0*)?\s*(mm|m|cm)?')


def _reach(context, body: str) -> str:
    """A length well past the body all round (four times its diagonal), for a prism that must cut through it; 2 m when it is not built."""
    try:
        draft = _draft(context)
        cached = context.state.get('evaluation')
        if not cached or cached[0] != draft.revision:
            cached = context.state['evaluation'] = (draft.revision, draft.context())
        meshes, _ = cached[1].built()
        box = next(m['bounds'] for m in meshes or [] if isinstance(m, dict) and m.get('label') == body and m.get('bounds'))
        return f'{max(4 * sum((box[i + 3] - box[i]) ** 2 for i in range(3)) ** 0.5, 0.01) * 1000:.4g} mm'
    except Exception:   # noqa: BLE001
        return '2 m'


def _part_from_form(context, form, plane, entities, offset='', wall='2 mm', gap='0.2 mm', cut_from='', name='', sizes=None, way='normal'):
    """A part cut from the outer form in one step: the skin over an outline (drawn on a plane inside the form, carried out along its normal), walled
    inward, and smaller than the outline by gap all round; with cut_from, the opening is cut from that body too (surfacing audit, agents 10)."""
    form = str(form or '').strip().removesuffix('.solid').removesuffix('.body') or _last_body(context)
    if _module(context, form) is None:
        raise ToolError(f'There is no body {form!r}.', hint='Bodies: ' + ', '.join(_bodies(context)) + '. form is the whole outer form the part is cut from.')
    base = re.sub(r'\W', '_', str(name or 'cover')) or 'cover'      # the form as named: the outer skin, not a shell made from it
    sketch, check = _station(context, {'plane': plane, 'offset': offset, 'entities': entities, 'sizes': sizes}, 'outline', 0, base)
    if check.get('closed') is False:
        return _report(context, sketch, {'part': 'not made', 'advice': f'{sketch} does not close: fix it (draft_set_input on its entities) and call part_from_form again with the outline.'})
    before = {row['name'] for row in _modules(context)}
    bindings = {'profile': f'{sketch}.profile', 'plane': f'{sketch}.plane', 'distance': _reach(context, form)}
    if str(way or 'normal').lower() == 'reverse':
        bindings['flip'] = 'true'
    _insert(context, 'Geometry.Solids.ExtrudeClosedProfile', bindings, _free(context, f'{base}_through'), None)
    prism = _added(context, before)
    gapped = gap and not ZERO.fullmatch(str(gap).strip())
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Operations.SkinBand', {'solid': _solid_of(context, form), 'within': f'{prism}.solid', 'plane': f'{sketch}.plane',
                                                     'thickness': wall, 'side': '"inside"'}, _free(context, f'{base}_full' if gapped else base), None)
    part = _added(context, before)
    if gapped:      # the skin band follows the whole outline; the gap is then taken off its sides (a band grown from a shrunk prism does not close)
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Operations.OffsetSolid', {'solid': f'{prism}.solid', 'distance': '-' + str(gap).strip().lstrip('+-')}, _free(context, f'{base}_inside_gap'), None)
        inside = _added(context, before)
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Boolean.BooleanIntersection', {'target': f'{part}.solid', 'tool': f'{inside}.solid'}, _free(context, base), None)
        part = _added(context, before)
    part = _shown(context, part)
    extra = {'outline': sketch, 'form': form, 'wall': wall, 'gap': gap}
    if cut_from:
        body = str(cut_from).strip().removesuffix('.solid').removesuffix('.body')
        if _module(context, body) is None:
            raise ToolError(f'There is no body {body!r} to cut the opening from.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
        body = _finished_from(context, body) or body
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Boolean.BooleanDifference', {'target': _solid_of(context, body), 'tool': f'{prism}.solid'}, _free(context, f'{body}_opening'), None)
        extra['opening_in'], extra['opening'] = body, _shown(context, _added(context, before))
    return _report(context, part, {**extra, **_went(context, part), **_spans(context)})


FEATURES = ('ExtrudeCut', 'ExtrudeCutThroughAll', 'BooleanUnion', 'HoleAtPoints', 'LinearFeaturePattern', 'CircularFeaturePattern', 'MirrorFeature',
            'Fillet', 'Chamfer', 'Hole', 'HoleSeries')
AXES = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}


def _solid_ports(context, name: str) -> list[str]:
    """The references to every solid a module gives: [`base.solid`], or [`row.solids[0]`, `row.solids[1]` ...] for a list."""
    row = _module(context, str(name).strip())
    if row is None:
        raise ToolError(f'There is no body {name!r}.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
    outputs = {str(item.get('name')): str(item.get('type', '')) for item in _class(context, row).outputs}
    ones = [port for port, kind in outputs.items() if kind == 'Solid']
    if len(ones) > 1 and is_part_class(row.get('class')):      # a project's part of several bodies (body, body_2 ...): every one goes in the assembly,
        return [f'{row["name"]}.{port}' for port in ones]                # not the first alone (floor lamp, 2026-12-19: the Arm's ears and collar were never placed)
    if ones:
        return [f'{row["name"]}.{ones[0]}']
    many = next((port for port, kind in outputs.items() if kind.replace(' ', '') == 'List<Solid>'), '')
    if not many:
        raise ToolError(f'{row["name"]} ({_short(row)}) makes no solid.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
    return [f'{row["name"]}.{many}[{index}]' for index in range(_count(context, row['name'], many))]


def _solid_list(context, bodies: list[str]):
    """The solids of some bodies as a List<Solid> input: one list taken whole (it follows its count), else every solid by name."""
    ports = [port for body in bodies for port in _solid_ports(context, body)]
    return ports[0].split('[')[0] if len(bodies) == 1 and '[' in ports[0] else ports


def _shown(context, name: str) -> str:
    """The module drawn as a result of the model, when making it did not already take a result's place."""
    from mtstudio.studio.studio_commands import _exposed_names
    if name and name not in _exposed_names(_draft(context).source):
        draft_tools._apply(context, 'module.edit', {'name': name, 'expose': True})
    return name


def _class(context, row: dict):
    item, _ = context.get('library').resolve(row['class'])
    if item is None:
        raise ToolError(f'The class of {row["name"]} ({row["class"]}) is not in the library.')
    return item


def _bodies(context) -> list[str]:
    """The modules that give a solid, in the order they were made."""
    out = []
    for row in _modules(context):
        item, _ = context.get('library').resolve(row['class'])
        if item is not None and any(str(port.get('type', '')).replace(' ', '') in ('Solid', 'List<Solid>') for port in item.outputs):
            out.append(row['name'])
    return out


def _count(context, module: str, port: str) -> int:
    """How many solids a list output holds, from the build of the draft."""
    built = _draft(context).context()
    built.built()
    for entry in built.program_trace or []:
        if str(entry.get('instance_path', '')).split('.')[1:] == [module]:
            value = (entry.get('outputs') or {}).get(port)
            if isinstance(value, list) and value:
                return len(value)
    raise ToolError(f'{module} has not built, so its solids cannot be counted.', hint='draft_measure(evaluator="model.builds") says why.')


def _dressed(context, body: str) -> str:
    """The step that gave this body its material or look, when one did: the part holds that one. Grouping the bare body left both in the model, and every
    part was counted twice (welded rib, 2026-12-23)."""
    seen = {body}
    while True:
        after = next((row['name'] for row in _modules(context) if row['name'] not in seen and _short(row) in ('AssignMaterial', 'BodyAppearance')
                      and re.sub(r'\s', '', str((row.get('bindings') or {}).get('solid') or '')) == f'{body}.solid'), '')
        if not after:
            return body
        seen.add(after)
        body = after


def _part_component(context, bodies, name, colour, material, grounded, on):
    if isinstance(bodies, str):
        bodies = [part.strip() for part in re.split(r'[,\s]+', bodies) if part.strip()]
    bodies = [re.sub(r'\.\w+(\[\d+\])?$', '', str(item)) for item in (bodies or [])]
    if not bodies:
        raise ToolError('part_component needs the bodies it groups.', hint='part_component(bodies=["layer1", "layer2"], name="front wall", colour="#d23c32")')
    title = str(name or bodies[0]).strip()
    module = re.sub(r'\W+', '_', title).strip('_') or 'component'
    if module[0].isdigit():
        module = 'part_' + module
    renamed = {}
    taken = _module(context, module)
    if taken is not None and not re.search(r'\.(Assembly|Joints)\.', str(taken.get('class', ''))):
        # The part takes its name, and the feature that had it (the first extrude, often) is renamed: a component that came out as board_2 beside
        # an extrude called board made board.top and board_2.top mean different things, and a mate meant for the part went on the bare extrude
        # (tic-tac-toe, 2026-12-22).
        new = _free(context, f'{module}_shape')
        draft_tools._apply(context, 'module.rename', {'name': module, 'new_name': new})
        renamed[module] = new
        bodies = [new if body == module else body for body in bodies]
    bodies = list(dict.fromkeys(_dressed(context, body) for body in bodies))
    solids = _solid_list(context, bodies)
    before = {row['name'] for row in _modules(context)}
    bindings = {'solids': solids, 'name': title}
    for key, value in (('colour', colour), ('material', material)):
        if str(value or '').strip():
            bindings[key] = str(value).strip()
    if grounded:
        bindings['grounded'] = 'true'
    _insert(context, 'Geometry.Assembly.Component', bindings, _free(context, module), None)
    made = _shown(context, _added(context, before))
    extra = {'holds': bodies, 'solids': sum(len(_solid_ports(context, body)) for body in bodies),
             **({'renamed': '; '.join(f'the feature {old} is now {new}, so {old} names this part' for old, new in renamed.items())} if renamed else {})}
    if str(on or '').strip():
        extra['mate'] = _hold(context, made, str(on).strip())
    elif not grounded:
        extra['next'] = f'{made} is not held yet: assembly_attach(part="{made}.bottom", to="the part it sits on.top") puts it on a face and holds it, part_mate(part="{made}", to="that part") holds it where it is drawn, or grounded=true for the base part.'
    return _report(context, made, extra)


def _dressed(context, name: str) -> str:
    """The step that gives a part its material or look, when one stands after it: mated without it, the part was there twice, bare and dressed (2027-01-02)."""
    last = _finished_from(context, name)
    row = _module(context, last) if last and last != name else None
    return last if row is not None and _short(row) in ('AssignMaterial', 'BodyAppearance') else name


def _hold(context, part: str, to: str) -> str:
    """A rigid mate that keeps `part` where it is drawn and makes it follow `to`: -> the mate's module."""
    solids, parent = _solid_ports(context, _dressed(context, part)), _solid_ports(context, _dressed(context, to))[0]
    if part == to:
        raise ToolError('A part is held by another part, not by itself.')
    before, parent, rest = {row['name'] for row in _modules(context)}, *_parent_pose(context, to, parent)
    if len(solids) == 1 and '[' not in solids[0]:
        _insert(context, 'Geometry.Joints.AsBuiltJoint', {'solid': solids[0], 'parent': parent, 'kind': 'rigid', **({'parentRest': rest} if rest else {})}, _free(context, f'{part}_on_{to}'), None)
    else:      # every solid of a component by one frame, from and to the same place: nothing moves
        origin = _plane_origin(context)
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Assembly.MateSolids', {'solids': _solid_list(context, [part]), 'parent': parent, 'fromPoint': origin, 'toPoint': origin, **({} if rest else {'toFrame': 'parent'})}, _free(context, f'{part}_on_{to}'), None)
    return _shown(context, _added(context, before))


def _parent_pose(context, to: str, parent: str) -> tuple[str, str]:
    """(the parent as it stands now, the pose it was put in): a joint moves a part by every move of its parent, so the place of a part that was
    put somewhere must be taken off again, or the part held on it flies off by that much (a landing gear leg, 2026-12-17: its axles stood 1,280 mm
    too high). A parent that is itself held where it is drawn is followed through that joint. The second is '' where the parent was not moved."""
    text = _draft(context).source
    held = next((row['name'] for row in _modules(context) if _short(row) == 'AsBuiltJoint' and re.search(rf'\b{re.escape(row["name"])}\.solid\s*=\s*{re.escape(parent)}\s*;', text)), '')
    return (f'{held}.solid' if held else parent), parent if held or re.search(rf'\b{re.escape(to)}\.place[A-Z]\w*\s*=', text) else ''


def _plane_origin(context) -> str:
    """A point at the origin: one the draft has, else a new one."""
    from mtstudio.harness.draft_tools import _origin_point
    found = _origin_point(_draft(context))
    if found:
        return found
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Points.PointXYZ', {'x': '0 m', 'y': '0 m', 'z': '0 m'}, _free(context, 'origin_point'), None)
    return _added(context, before) + '.point'


def _part_mate(context, part, to):
    for name in (part, to):
        if _module(context, str(name or '').strip()) is None:
            raise ToolError(f'There is no part {name!r}.', hint='Parts: ' + ', '.join(_bodies(context)) + '.')
    made = _hold(context, str(part).strip(), str(to).strip())
    return _report(context, made, {'part': part, 'held_by': to, 'note': f'{part} stays where it is drawn and follows {to}. To move it onto a face instead, use '
                                                                        'draft_apply(command="module.mate", params={"line": "fix lid.bottom on box.top;"}); hinge and slide are for a part that moves.'})


def _is_body(context, row: dict) -> bool:
    """Whether a module makes a body of its own (an extrude, a revolve, a box) and does not change one: it is repeated as a whole."""
    item = _class(context, row)
    return not any(str(port.get('type', '')).replace(' ', '') in ('Solid', 'List<Solid>') and port.get('required') for port in item.inputs)


# steps that give the same body in another place, size or colour: what they give is a body, not a feature of one
MOVED = ('MirrorSolid', 'TranslateSolid', 'RotateSolid', 'PlaceSolid', 'PlaceByMatrix', 'PlaceOnPath', 'MoveCopy', 'MoveToTouch', 'AlignSolid', 'LayOnFace',
         'ScaleSolid', 'AssignMaterial', 'BodyAppearance')


def _whole(context, row: dict) -> bool:
    """Whether a module is repeated or mirrored as a whole body: one of its own, or one that was only moved or coloured."""
    return _short(row) in MOVED or _is_body(context, row)


def _feature(context, feature: str) -> str:
    """The feature module to repeat: a cut, a boss (the join that added it), a hole, a fillet or an earlier pattern or mirror, made last.
    A feature that a later step already builds on is refused: its copies would take the place of its result and drop that later step."""
    feature = str(feature or '').strip().removesuffix('.solid')
    row = _module(context, feature)
    if row is None:
        made = ', '.join(row['name'] + ' (' + _short(row) + ')' for row in _modules(context) if _short(row) in FEATURES) or 'none yet'
        raise ToolError(f'There is no feature {feature!r}.', hint=f'Features: {made}. Make one first: part_cut for a hole or pocket, part_extrude then part_join for a boss.')
    finished = _finished_from(context, feature)
    if finished and finished != feature and not _whole(context, row):      # a whole body is copied beside what was made of it
        raise ToolError(f'{feature} is not the last step: {finished} is built on it, so its copies would drop {finished}.',
                        hint=f'Repeat a feature straight after making it. Undo back to {feature} with draft_undo, or repeat {finished} instead if it is the same kind of feature.')
    return feature


def _direction(text, what='direction') -> tuple:
    """x, -y, z, or three numbers ("1, 0, 0") as a direction."""
    word = str(text or 'x').strip().upper().replace(' ', '')
    sign = -1 if word.startswith('-') else 1
    if word.lstrip('+-') in AXES:
        return tuple(sign * c for c in AXES[word.lstrip('+-')])
    numbers = re.findall(r'-?\d+(?:\.\d+)?', word)
    if len(numbers) == 3 and any(float(n) for n in numbers):
        return tuple(float(n) for n in numbers)
    raise ToolError(f'{what} is x, y or z (with - for the other way) or three numbers, not {text!r}.', hint='direction="x", or direction="1, 1, 0".')


def _body_steps(body: str, count: int, spacing, way: tuple, count2: int, spacing2, way2: tuple) -> dict:
    """The inputs that repeat a whole body: a step (dx, dy, dz) along the direction, and a second one for a grid."""
    def step(distance, direction, tail=''):
        length = sum(c * c for c in direction) ** 0.5
        return {f'd{axis}{tail}': f'({distance}) * {c / length:.9g}' if c else '0 mm' for axis, c in zip('xyz', direction)}
    if count2 > 1:
        return {'solid': f'{body}.solid', 'countA': count, 'countB': count2, **step(spacing, way, 'A'), **step(spacing2, way2, 'B')}
    return {'solid': f'{body}.solid', 'count': count, **step(spacing, way)}


def _part_pattern(context, feature, kind, count, spacing, direction, axis, angle, count2, spacing2, direction2, name):
    feature = _feature(context, feature)
    kind = str(kind or 'linear').strip().lower()
    try:
        count = int(count)
    except (TypeError, ValueError):
        raise ToolError(f'count is a whole number (every copy, the feature itself included), not {count!r}.', hint='count=6 for six holes round a bolt circle.') from None
    before = {row['name'] for row in _modules(context)}
    whole = _whole(context, _module(context, feature))      # a body of its own: copies of it, side by side (LEGO house, 2026-12-13: "sketch_extrude is not a feature")
    note = ({'note': 'The copies are separate bodies. Copies that should be one body with each other: part_extrude with onto (a boss), then pattern that join. '
                     'Separate on purpose: part_component groups them as one part.'} if whole else {})
    if kind in ('circular', 'circle', 'polar', 'ring'):
        ref = str(axis or 'Z').strip()
        line = f'Origin.{ref.upper()}' if ref.upper() in AXES else ref
        bindings = {'feature': f'{feature}.solid', 'axis': line, 'count': count}
        if angle:
            bindings['angle'] = angle
        if whole:
            bindings = {('solid' if key == 'feature' else key): value for key, value in bindings.items()}
        _insert(context, 'Geometry.Operations.CircularPattern' if whole else 'Geometry.Operations.CircularFeaturePattern', bindings, _free(context, name), None)
    elif kind in ('linear', 'line', 'row', 'grid', 'rectangular'):
        if not spacing:
            raise ToolError('A linear pattern needs spacing: the distance between neighbouring copies, with a unit.', hint='part_pattern(feature="slot", kind="linear", count=5, spacing="12 mm", direction="x")')
        nx, ny, nz = _direction(direction)
        bindings = {'feature': f'{feature}.solid', 'nx': nx, 'ny': ny, 'nz': nz, 'spacing': spacing, 'count': count}
        if count2 and int(count2) > 1:
            nx2, ny2, nz2 = _direction(direction2 or 'y', 'direction2')
            bindings.update({'count2': int(count2), 'spacing2': spacing2 or spacing, 'nx2': nx2, 'ny2': ny2, 'nz2': nz2})
        if whole:
            bindings = _body_steps(feature, count, spacing, (nx, ny, nz), int(count2 or 1), spacing2 or spacing, _direction(direction2 or 'y', 'direction2'))
        _insert(context, 'Geometry.Operations.' + (('RectangularPattern' if 'countA' in bindings else 'LinearPattern') if whole else 'LinearFeaturePattern'), bindings, _free(context, name), None)
    else:
        raise ToolError(f'kind is linear or circular, not {kind!r}.', hint='circular: copies round an axis (a bolt circle); linear: a row (count2 for a grid).')
    return _report(context, _shown(context, _added(context, before)), {'repeated': feature, **note, **_spans(context)})


def _part_mirror(context, feature, plane, name):
    feature = _feature(context, feature)
    ref = _plane_ref(context, plane or 'YZ')
    before = {row['name'] for row in _modules(context)}
    if _whole(context, _module(context, feature)):      # a wing, a wheel: the other side is a body of its own, not a change to this one
        _insert(context, 'Geometry.Operations.MirrorSolid', {'solid': f'{feature}.solid', 'plane': ref}, _free(context, name), None)
        return _report(context, _added(context, before), {'mirrored': feature, 'across': ref, 'note': 'The mirror image is a separate body. Two halves of one '
                                                          'body that touch: join them with part_join.', **_spans(context)})
    _insert(context, 'Geometry.Operations.MirrorFeature', {'feature': f'{feature}.solid', 'plane': ref}, _free(context, name), None)
    return _report(context, _added(context, before), {'mirrored': feature, 'across': ref, **_spans(context)})


def _draft_solids(context, source_path: str = '') -> list:
    """The solids of the draft as built now (one build per draft revision, shared with draft_measure), or of a saved file (TL-004)."""
    from mtstudio.harness import part_grade
    if source_path or context.state.get('draft') is None:
        from mtstudio.harness import studio_tools
        draft = studio_tools.subject(context, source_path)
    else:
        draft = _draft(context)
    cached = context.state.get('evaluation')
    if not cached or cached[0] != draft.revision:
        cached = context.state['evaluation'] = (draft.revision, draft.context())
    meshes, _ = cached[1].built()
    if not meshes:
        raise ToolError('The draft has no solid to probe yet.', hint='Make a body first with part_extrude.')
    from mtstudio.kernel.geometry_export import _shapes
    return part_grade._solids([shape for _, shape in _shapes(meshes)[0]])


def _point_mm(text) -> tuple[float, float, float]:
    values = text if isinstance(text, (list, tuple)) else re.findall(r'-?\d+(?:\.\d+)?', str(text))
    if len(values) != 3:
        raise ToolError(f'A point is three numbers in mm: x, y, z (got {text!r}).', hint='points=["44, -14, 16", "10, -24, 50"]')
    return tuple(float(v) for v in values)


def probe_points(solids: list, points: list) -> list[dict]:
    """Each point (mm): inside the material, empty, or on a face."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    out = []
    for item in points:
        x, y, z = _point_mm(item)
        state = 'empty'
        for solid in solids:
            found = BRepClass3d_SolidClassifier(solid, gp_Pnt(x / 1000, y / 1000, z / 1000), 1e-7).State()
            if found == TopAbs_IN:
                state = 'material'
                break
            if found == TopAbs_ON:
                state = 'on a face'
        out.append({'at_mm': [x, y, z], 'is': state})
    return out


def _part_probe(context, points, source_path=''):
    """Points inside or outside the part, and its round holes with their axes: what checks a part against its description."""
    from mtstudio.harness import part_grade
    solids = _draft_solids(context, source_path)
    if isinstance(points, str):
        points = [part for part in re.split(r';|\n', points) if part.strip()]
    holes = [{'diameter_mm': hole['diameter_mm'], 'axis': {(1, 0, 0): 'x', (0, 1, 0): 'y', (0, 0, 1): 'z'}.get(tuple(round(abs(c)) for c in hole['axis']), list(hole['axis'])),
              'axis_through_mm': list(hole['at_mm'])} for solid in solids for hole in part_grade.round_holes(solid)]
    box = part_grade._box(solids)
    data = {'probes': probe_points(solids, list(points or [])), 'bodies': len(solids), 'holes': holes,
            'box_mm': {'x': [round(box[0] * 1000, 2), round(box[3] * 1000, 2)], 'y': [round(box[1] * 1000, 2), round(box[4] * 1000, 2)], 'z': [round(box[2] * 1000, 2), round(box[5] * 1000, 2)]},
            'note': "A hole's axis_through_mm is the point of its axis line nearest the origin: a hole along y at x 44, z 16 reads [44, 0, 16]."}
    shown = source_path or (context.state['draft'].source_path if context.state.get('draft') is not None else '')
    return result(data, [source('model', shown)])


NAME = Param('name', 'string', 'A name for what is made (optional)', False)


def register_tools():
    register(Tool('part.sketch', 'Sketch on a plane', 'Start a sketch on a plane in one step: XY, XZ or YZ (added if the draft has none) or a plane module. Give the sketch statements (rectangle, circle, line, arc, tangent, fillet...; repeats: pattern ROW linear DU DV COUNT ITEM or pattern RING circular CENTRE COUNT ITEM, not one statement per copy). The answer says whether the outline closes and what is left free.',
                  (Param('plane', 'string', 'XY, XZ, YZ, or a plane module name such as plane1'), Param('entities', 'array', 'The sketch statements: a list of strings, or one statement per line. O is the origin, already there. A length may be a sum of the part\'s parameters: circle rim c strut_d/2', False, default=[]),
                   Param('corners', 'array', 'The short way for an outline of straight sides: its corners in order, from sizes. Points p1..., sides s1... and dimensions are written for you; entities may add holes: ["0, 0", "length, 0", "length, height round 3 mm", "0, height"]', False, default=[]),
                   Param('turn', 'string', 'With corners, a turned part: v or u, the axis it is turned round; the corners are half the section, for RevolveProfile', False),
                   Param('dimensions', 'array', 'Dimension values for #0, #1... in the statements (optional), such as ["100 mm", "60 mm"]', False, default=[]), NAME,
                   Param('sizes', 'array', 'Named sizes the statements use by name (optional), such as ["width = 100 mm", "corner = width / 10"]', False, default=[]),
                   Param('offset', 'string', 'How far to move the sketch along the plane\'s normal, such as 40 mm or inputs.height (optional): no offset plane is needed', False)),
                  _part_sketch, access='propose', returns='{made, plane, sketch: {solved, closed, dof}, modules}',
                  aliases=(('statements', 'entities'), ('lines', 'entities'), ('shapes', 'entities'), ('sketch', 'name'), ('on', 'plane')),
                  example='part_sketch(plane="XY", entities=["point c 0 0", "rectangle r centre c 100mm 60mm", "circle hole c 10mm"], name="base_sketch")'))
    register(Tool('part.extrude', 'Extrude a sketch', 'Make a body from a closed sketch in one step: its profile and plane come from the sketch. For a shape that is straight through its thickness; a turned, hollow, bent or swept shape has its own feature (mt_find_class: RevolveProfile, ShellSolid, BaseFlange, Sweep). way: normal (along the plane normal), reverse, or both (half each way; the distance is the total). onto: join it onto a body as a boss in the same step.',
                  (Param('sketch', 'string', 'The sketch module, such as base_sketch'), Param('distance', 'string', 'How far, with a unit, such as 15 mm'),
                   Param('way', 'string', 'normal, reverse or both (optional, normal)', False, WAYS), NAME,
                   Param('onto', 'string', 'A body to join the extrude onto, as a boss (optional): the answer names the join to pattern', False)),
                  _part_extrude, access='propose', returns='{made, modules}',
                  aliases=(('profile', 'sketch'), ('depth', 'distance'), ('height', 'distance'), ('length', 'distance'), ('direction', 'way')),
                  example='part_extrude(sketch="base_sketch", distance="15 mm", name="base")'))
    register(Tool('part.cut', 'Cut with a sketch', 'Cut a closed sketch out of a body in one step (a straight cut; a hole of a standard size is a hole feature, IsoHoleSeries): through everything, or to a depth. The body is the last one made unless you name it.',
                  (Param('sketch', 'string', 'The sketch module whose outline is cut'), Param('depth', 'string', 'through (the default), or a depth with a unit such as 10 mm', False),
                   Param('body', 'string', 'The body to cut (optional: the last body made)', False), Param('way', 'string', 'normal, reverse or both (the depth goes each way), for a cut to a depth (optional)', False, WAYS), NAME),
                  _part_cut, access='propose', returns='{made, cut_from, modules}',
                  aliases=(('profile', 'sketch'), ('distance', 'depth'), ('solid', 'body'), ('target', 'body'), ('direction', 'way')),
                  example='part_cut(sketch="hole_sketch", depth="through")'))
    register(Tool('part.loft', 'Loft through sections', 'A smooth body through two or more section sketches in one call, each on its plane (XY, XZ, YZ or a plane module, '
                  'moved along its normal by offset), and optionally rails: open sketches the skin follows, each touching every section from the first to the last. '
                  'The sketches and the loft are made together; the answer says which sketches were made and where the body is. For a form such as a mouse, a handle, a bottle.',
                  (Param('sections', 'array', 'In order along the loft, each {"plane": "XY", "offset": "40 mm", "entities": [sketch statements], "sizes": [...] (optional)}'),
                   Param('rails', 'array', 'Rails (optional), each {"plane": "XZ", "entities": [an open line, arc or spline]}: the skin follows them', False, default=[]),
                   Param('continuity', 'string', 'How smooth through the sections: C0, C1 or C2 (default)', False, CONTINUITY),
                   Param('fit', 'string', 'With rails: stretch (each part of a section toward its nearest rail, default) or scale (the whole section evenly)', False, ('stretch', 'scale')),
                   NAME, Param('onto', 'string', 'A body to join the loft onto (optional)', False)),
                  _part_loft, access='propose', returns='{made, sections, rails, body_mm, modules}',
                  aliases=(('profiles', 'sections'), ('guides', 'rails'), ('guide', 'rails')),
                  example='part_loft(sections=[{"plane": "YZ", "entities": ["point c 0 0", "ellipse e c 12mm 8mm"]}, {"plane": "YZ", "offset": "60 mm", "entities": ["point c 0 0", "ellipse e c 30mm 18mm"]}], name="body")'))
    register(Tool('part.from_form', 'Cut a part from the form', 'A cover, panel or button cut from the outer form in one step: the outline is drawn on a plane inside the form '
                  '(moved along its normal by offset) and carried out along the plane\'s normal (way reverse: the other way); the part is the skin it reaches, walled inward by wall '
                  'and smaller than the outline by gap all round. cut_from cuts the opening for it out of another body (the housing) in the same step. '
                  'Both come from the same skin, so they match.',
                  (Param('form', 'string', 'The outer form, by name (optional: the last body made)', False), Param('plane', 'string', 'The plane the outline is drawn on: XY, XZ, YZ or a plane module'),
                   Param('entities', 'array', 'The outline: closed sketch statements'), Param('offset', 'string', 'Move the plane along its normal by this, with a unit (optional)', False),
                   Param('wall', 'string', 'The part\'s wall, with a unit (default 2 mm)', False, default='2 mm'),
                   Param('gap', 'string', 'The gap all round between the part and its opening, with a unit (default 0.2 mm; 0 for none)', False, default='0.2 mm'),
                   Param('cut_from', 'string', 'A body to cut the opening out of, such as the housing (optional)', False), NAME,
                   Param('way', 'string', 'normal (the default: along the plane normal) or reverse, toward the skin the part is cut from', False, ('normal', 'reverse')),
                   Param('sizes', 'array', 'Named sizes the outline uses (optional), as in part_sketch', False, default=[])),
                  _part_from_form, access='propose', returns='{made, outline, opening, body_mm, modules}',
                  aliases=(('body', 'form'), ('outline', 'entities'), ('thickness', 'wall'), ('clearance', 'gap'), ('housing', 'cut_from')),
                  example='part_from_form(form="mouse_form", plane="XY", offset="40 mm", entities=["point a 20mm 0", "point b 40mm 0", "slot s a b 12mm"], wall="1.5 mm", gap="0.3 mm", cut_from="top_shell", name="button")'))
    register(Tool('part.join', 'Join bodies', 'Join two or more bodies into one, the main body first. Use it after making bodies that touch or overlap. Pieces that stay separate (a fit gap, bricks, boards) are grouped with part_component instead.',
                  (Param('bodies', 'array', 'The bodies to join, main body first: a list such as ["base", "boss"]. A pattern joins all its copies'), NAME),
                  _part_join, access='propose', returns='{made, joined, modules}',
                  aliases=(('solids', 'bodies'), ('parts', 'bodies')), example='part_join(bodies=["base", "boss"], name="body")'))
    register(Tool('part.component', 'Group bodies as a part', 'Group bodies into one named part of an assembly in one step, with one colour and one material for all of them. '
                  'They stay separate solids where they are drawn, so it is right for bricks, boards and pieces with a fit gap between them. grounded: the base part. '
                  'on: the part it sits on, which then holds it.',
                  (Param('bodies', 'array', 'The bodies to group, such as ["layer1", "layer2"] or a pattern'), Param('name', 'string', 'The part\'s name, such as front wall'),
                   Param('colour', 'string', 'One colour for every solid: #rrggbb or a colour name (optional)', False), Param('material', 'string', 'One material for every solid, such as ABS Plastic or Oak (optional; it gives the mass)', False),
                   Param('grounded', 'boolean', 'The base part, which does not move (optional)', False, default=False),
                   Param('on', 'string', 'The part it sits on: it is held there, where it is drawn (optional)', False)),
                  _part_component, access='propose', returns='{made, holds, solids, mate, modules}',
                  aliases=(('solids', 'bodies'), ('parts', 'bodies'), ('color', 'colour'), ('fixed', 'grounded'), ('parent', 'on'), ('to', 'on')),
                  example='part_component(bodies=["layer1", "layer2"], name="front wall", colour="#d23c32", material="ABS Plastic", on="baseplate")'))
    register(Tool('part.mate', 'Hold a part on another', 'Mate a part that is already drawn in its place to the part it sits on, in one step: it stays where it is and follows that part. '
                  'For a part that must move to a face, or that turns or slides, use draft_apply with module.mate and one line: fix lid.bottom on box.top; hinge door.pin in frame.barrel;',
                  (Param('part', 'string', 'The part or component to hold, such as roof'), Param('to', 'string', 'The part that holds it, such as walls')),
                  _part_mate, access='propose', returns='{made, part, held_by, modules}',
                  aliases=(('solid', 'part'), ('body', 'part'), ('parent', 'to'), ('on', 'to')), example='part_mate(part="roof", to="walls")'))
    register(Tool('part.offset_plane', 'Offset a plane', 'A plane parallel to another, a distance along its normal (negative for the other side). Sketch on it with part_sketch.',
                  (Param('plane', 'string', 'XY, XZ, YZ or a plane module'), Param('distance', 'string', 'How far, with a unit, such as 55 mm or -30 mm'), NAME),
                  _part_offset_plane, access='propose', returns='{made, from, modules}',
                  aliases=(('from', 'plane'), ('offset', 'distance')), example='part_offset_plane(plane="XY", distance="55 mm", name="top")'))
    register(Tool('part.pattern', 'Pattern a feature', 'Repeat a feature you just made (a cut or hole, a boss made with part_extrude then part_join, a fillet): circular puts count copies '
                  'round an axis (a bolt circle: the feature itself is the first, the rest spread evenly over 360 deg); linear puts count copies spacing apart along a '
                  'direction, and count2 adds a second direction for a grid. A whole body (an extrude of its own, such as one layer of bricks) is repeated as separate bodies. Make one, then pattern it: never draw each copy.',
                  (Param('feature', 'string', 'The feature module to repeat, such as hole1 or boss_join'), Param('kind', 'string', 'circular or linear'),
                   Param('count', 'integer', 'How many in all, the feature itself included'),
                   Param('spacing', 'string', 'linear: distance between neighbours with a unit, such as 12 mm', False),
                   Param('direction', 'string', 'linear: x, y or z (-x for the other way), or three numbers', False, default='x'),
                   Param('axis', 'string', 'circular: X, Y or Z through the origin (default Z), or a line module output such as hub_axis.line', False),
                   Param('angle', 'string', 'circular: the angle the copies spread over (default 360 deg)', False),
                   Param('count2', 'integer', 'linear: copies in a second direction, for a grid (optional)', False, default=1),
                   Param('spacing2', 'string', 'linear: spacing in the second direction (default: spacing)', False),
                   Param('direction2', 'string', 'linear: the second direction (default y)', False), NAME),
                  _part_pattern, access='propose', returns='{made, repeated, modules}',
                  aliases=(('of', 'feature'), ('seed', 'feature'), ('type', 'kind'), ('number', 'count'), ('instances', 'count'), ('pitch', 'spacing'), ('distance', 'spacing')),
                  example='part_pattern(feature="hole1", kind="circular", count=6, axis="Z")'))
    register(Tool('part.mirror', 'Mirror', 'Make a feature you just made (a cut, a hole, a boss join, a pattern) again on the other side of a plane: '
                  'XY, XZ, YZ through the origin, or a plane module. A whole body (a wing, a wheel) gives its mirror image as a separate body. '
                  'A symmetric design: build one side, mirror it.',
                  (Param('feature', 'string', 'The feature or whole body to mirror, such as notch1 or right_wing'), Param('plane', 'string', 'XY, XZ, YZ, or a plane module (default YZ)', False), NAME),
                  _part_mirror, access='propose', returns='{made, mirrored, across, modules}',
                  aliases=(('of', 'feature'), ('across', 'plane'), ('about', 'plane')), example='part_mirror(feature="notch1", plane="YZ")'))
    register(Tool('part.probe', 'Probe the part', 'Check the part against what was asked: for each point (x, y, z in mm) whether it is in the material, empty or on a face; '
                  'and every round hole with its diameter, its axis (x, y or z) and where the axis runs. Probe one point that must be solid and one that must be '
                  'empty for each feature the task states: a wall, a step, a slot, the middle of a hole.',
                  (Param('points', 'array', 'Points in mm as "x, y, z" strings, such as ["44, -14, 16", "50, -24, 60"]', False, default=[]),
                   Param('source_path', 'string', 'A saved model to probe instead of the open draft (optional)', False, default='')),
                  _part_probe, access='read', returns='{probes: [{at_mm, is}], bodies, holes: [{diameter_mm, axis, axis_through_mm}], box_mm}',
                  aliases=(('point', 'points'), ('at', 'points')), example='part_probe(points=["44, -14, 16", "50, -24, 60"])'))


PART_TOOLS = ['part.sketch', 'part.extrude', 'part.loft', 'part.from_form', 'part.cut', 'part.join', 'part.pattern', 'part.mirror', 'part.offset_plane', 'part.component', 'part.mate', 'part.probe']

register_tools()
