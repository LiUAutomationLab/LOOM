"""A product of many parts, planned before anything is drawn and built one part file at a time (the user, 2026-12-17: "why isnt it building the
parts first then assembling them? maybe then we need a design architecture skill that connects things before it even know what to build first
and if a skeleton is needed"). A fighter jet asked for in the Chat came out as 41 blocks in one file: a Chat build could not make a part file.

Four tools for a live build, in the open assembly:
  - product.plan    the parts and what each one has, the shared sizes and the places (the skeleton), what joins what, sums that must agree.
                    Checked here, put to the person, and on their yes written into the assembly as its parameters and points;
  - product.part    opens one part of the plan in a file of its own: the part tools then work on that file;
  - product.finish  checks that part by itself, saves it in the project's folder for parts and puts it in the assembly at its places;
  - product.state   the plan, what is built, what is left.
The plan is kept with the project (harness/products/<Assembly>.json), so a later message goes on where this one stopped.
Several agents can draw the parts at the same time, each with its own file: product_team.py.

A part file is written to disk when it is finished, as document.write does with a document: an assembly can only hold a part that is a file.
A file this did not write, or that someone changed since, is never replaced. The assembly itself stays the person's unsaved draft.
"""
from __future__ import annotations

import contextlib
import json
import re
import time
from pathlib import Path

from mtstudio.harness import calc_tools, gear_trains, runs
from mtstudio.harness.draft import Draft
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source
from mtstudio.studio import project_places

IDS = ('product.plan', 'product.part', 'product.finish', 'product.state')
EDITS = {'product.plan', 'product.finish'}      # they change the open assembly: a live build shows it at once
MAX_PARTS, MAX_SIZES = 60, 80
AGREES = 0.005          # two sides of a check that differ by less than this share agree
PLAY_MM = {False: 0.05, True: 0.5}      # further from each other than this, two joined parts do not touch; more when one slides or turns in the other
FIT_SECONDS = 25.0      # the longest the gaps between joined parts may take
GAP_MM = 1.0            # parts that join and stand further apart than this do not touch
YES = 'Build it like this'
NO = 'Stop here, I want to change it'
MEND, KEEP = 'No, mend it', 'Yes, leave it so'
MOVES = re.compile(r'\b(turn|rotat|hing|pivot|swivel|slid|telescop|roll|spin|swing|mov)', re.I)      # joins that leave a motion
WORD = re.compile(r'^[a-z][A-Za-z0-9_]*$')
TYPES = {calc_tools.LENGTH: 'Length', calc_tools.ANGLE: 'Angle'}
# the steps that make no shape: what a part has beyond these is what was really built
NO_SHAPE = ('.Points.', '.Planes.', '.Sketches.', '.Curves.', '.Axes.', '.Appearance', 'AssignMaterial', 'BodyAppearance', '.Joints.', '.Frames.')

RULE = ('\n\nA product of more than about four different parts (a machine, a vehicle, landing gear, furniture with fittings): do not draw it in the open file. '
        'Plan it first with product_plan (skill design-architecture), then build each part in a file of its own with product_part and product_finish. '
        'For one part, or a small assembly of a few simple ones, build it straight away and leave these tools alone.')


def grant(context: ToolContext) -> tuple:
    context.granted |= set(IDS)
    context.state['check_place'] = check_place
    return IDS


# ---- where the plan is kept ---------------------------------------------------------------------------------------------------------
def _home(context: ToolContext):
    """The assembly the product is built in: the open draft, or the one set aside while a part is open."""
    held = context.state.get('product_home')
    draft = held if held is not None else context.state.get('draft')
    if draft is None:
        raise ToolError('No file is open.')
    if getattr(draft, 'kind', 'model') != 'model':
        raise ToolError('A product is planned in an assembly, not in a drawing.')
    return draft


def _project(draft) -> str:
    from mtstudio.harness.outside_agent import project_of
    return project_of(draft.source_path)


def _file(root, source_path: str) -> Path:
    from mtstudio.harness.outside_agent import project_of
    return Path(root) / 'User Library' / project_of(source_path) / 'harness' / 'products' / f'{Path(source_path).stem}.json'


def load(root, source_path: str) -> dict | None:
    try:
        plan = json.loads(_file(root, source_path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return plan if isinstance(plan, dict) and isinstance(plan.get('parts'), list) else None


def _write(root, source_path: str, plan: dict) -> None:
    path = _file(root, source_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with runs._lock(path):
        runs._write_locked(path, plan)      # whole or not at all: another agent may be reading it


@contextlib.contextmanager
def changing(root, source_path: str):
    """The plan as it is now, to change a little of it: written back at the end, with nobody else's change lost between the two. Several agents finish parts at once."""
    with runs._lock(_file(root, source_path)):
        plan = load(root, source_path)
        if plan is None:
            raise ToolError('This assembly has no plan any more.')
        yield plan
        _write(root, source_path, plan)


def _keep(context: ToolContext, plan: dict) -> None:
    _write(context.root, _home(context).source_path, plan)
    _show(context, plan)


def _show(context: ToolContext, plan: dict) -> None:
    """The plan on the card. Nothing is written: another agent may have finished a part since `plan` was read."""
    shown, team = context.state.get('product_shown'), context.state.get('team')
    if shown is not None:
        shown(view(context.root, _home(context), plan, [*(team.working() if team is not None else []), open_part(context)]))


def _plan(context: ToolContext) -> dict:
    plan = load(context.root, _home(context).source_path)
    if plan is None or not plan.get('approved'):
        raise ToolError('This assembly has no agreed plan yet.', hint='Make one with product_plan (skill design-architecture).')
    return plan


def open_part(context: ToolContext) -> str:
    return str(context.state.get('product_part') or '')


def _row(plan: dict, name: str) -> dict:
    for row in plan['parts']:
        if row['name'].lower() == str(name or '').strip().lower():
            return row
    raise ToolError(f'The plan has no part {name!r}.', hint='Its parts: ' + ', '.join(row['name'] for row in plan['parts']) + '. product_plan again adds one.')


def _path(root, project: str, name: str) -> str:
    return project_places.part_file(root, project, name)


def _class(root, project: str, name: str) -> str:
    return project_places.part_class(root, project, name)


def picture(root, project: str, name) -> str:
    """A small picture of a part's saved file, as a data URL; '' when there is none to draw."""
    from mtstudio.studio.chat.check import picture_at
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    relative = _path(root, project, str(name))
    if not re.fullmatch(r'[A-Za-z]\w*', str(name)) or not (Path(root) / relative).is_file():
        return ''
    built = evaluate_library_workspace(Path(root), {'source_path': relative, 'source': _on_disk(root, relative)})
    return picture_at(built, None, 35, 28, size=(160, 120)) or ''


def _hash(text: str) -> str:
    from mtstudio.language.mt_source_document import content_hash
    return content_hash(text)


def _on_disk(root, relative: str) -> str | None:
    from mtstudio.language.mt_source_document import read_source
    path = Path(root) / relative
    return read_source(path) if path.is_file() else None


def view(root, home, plan: dict, working='') -> dict:
    """The plan as the card shows it: each part with where it stands, read from the files and the assembly and not from what was said. `working`: the part being
    drawn, or the names of several."""
    working = {working} if isinstance(working, str) else set(working)
    project = _project(home)
    used = [str(row.get('class') or '') for row in home.modules]
    rows = []
    for row in plan['parts']:
        there = row['name'] in (plan.get('built') or {}) or row.get('existing')
        there = there and (Path(root) / _path(root, project, row['name'])).is_file()
        placed = used.count(_class(root, project, row['name']))
        rows.append({**{key: row.get(key) for key in ('name', 'what', 'has', 'group', 'existing')}, **({'form': True} if row.get('form') else {}), **({'made': PROCESSES[row['made']][0]} if row.get('made') in PROCESSES else {}), 'count': max(1, len(row.get('at') or [])), 'placed': placed,
                     'size': (plan.get('built') or {}).get(row['name'], {}).get('size', ''),
                     **({'left_out': said} if (said := (plan.get('built') or {}).get(row['name'], {}).get('left_out')) else {}),      # why it was saved with a fault
                     'path': _path(root, project, row['name']), 'state': 'building' if row['name'] in working else 'done' if there and (placed or row.get('form')) else 'built' if there else 'to build'})
    return {'product': plan['product'], 'approved': bool(plan.get('approved')), 'parts': rows, 'sizes': [{key: row[key] for key in ('name', 'text')} for row in plan['sizes']],
            'places': [{'name': row['name'], 'text': row['text']} for row in plan['places']], 'joins': plan['joins'], 'checks': plan['checks'],
            'assumed': [*([f'How it is used: {plan["use"]}'] if plan.get('use') else []), *plan['assumed']], **({'sources': plan['sources']} if plan.get('sources') else {})}


def left(root, home) -> list[str]:
    """The parts of an agreed plan that are not in the assembly yet, in build order."""
    plan = load(root, home.source_path)
    later = (plan or {}).get('aside') or {}
    return sorted((row['name'] for row in view(root, home, plan)['parts'] if row['state'] != 'done'), key=lambda name: name in later) if plan and plan.get('approved') else []      # what was set aside comes last


def set_aside(context: ToolContext, why: str) -> str:
    """The open part is left for now, with its steps kept in the plan, so one part nobody gets right does not stop the other twenty. -> the part to go on with,
    or '' (and nothing done) when there is no other, or the others wait for this one."""
    plan, home, name = _plan(context), _home(context), open_part(context)
    later = plan.get('aside') or {}
    others = [other for other in left(context.root, home) if other != name and other not in later and name not in (_row(plan, other).get('cut_from') or [])]
    if not name or not others:
        return ''
    with changing(context.root, home.source_path) as plan:
        plan.setdefault('aside', {})[name] = str(why)[:300]
    close(context)
    return others[0]


# ---- reading a plan ------------------------------------------------------------------------------------------------------------------
def _lines(value) -> list[str]:
    rows = value if isinstance(value, (list, tuple)) else str(value or '').splitlines()
    return [str(row).strip() for row in rows if str(row).strip()]


def _read_sizes(given, faults: list, notes: list | None = None) -> tuple[list[dict], dict]:
    """["track = 2600 mm", "half = track / 2"] -> rows with a value, and the names for the sums after them. One that is no size ("battery = 650 mAh") is left
    out and noted: what needs it says so itself."""
    notes = faults if notes is None else notes
    rows, names = [], {}
    for text in _lines(given)[:MAX_SIZES]:
        try:
            done, after = calc_tools.run_steps([text], names)
        except calc_tools.CalcError as error:
            notes.append(f'Size "{text[:80]}" is left out: {str(error).partition("): ")[2] or error}')
            continue
        row = done[0]
        if '=' not in text or not WORD.match(row['name']):
            faults.append(f'Size "{text[:80]}" needs a name that starts with a small letter: wheel_base = 1200 mm.')
            continue
        if row['name'] in names:
            faults.append(f'The size {row["name"]} is given twice.')
            continue
        kind = TYPES.get(row['_value'].dim) or ('' if row['_value'].dim != calc_tools.NONE else 'Integer' if float(row['value']).is_integer() else 'Real')
        try:
            formula = calc_tools._mt(row['_tree'], names) if names else ''
        except ValueError:
            formula = ''
        rows.append({'name': row['name'], 'text': row['text'], 'type': kind, 'formula': formula if 'parameters.' in formula else row['text']})
        names = after
    return rows, names


BARE = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])(?!\s*(?:[*/^(]|[A-Za-z°"\']))')      # a number with no unit and nothing it multiplies


def _in_mm(text: str) -> str:
    """A place's sum with mm after each number that is added or taken away without a unit: "mouse_l - 15" is mouse_l - 15 mm. A factor (x / 2) stays one."""
    return BARE.sub(lambda found: found[0] if re.search(r'[*/^]\s*$', text[:found.start()]) else f'{found[0]} mm', text)


def _read_places(given, names: dict, faults: list, notes: list | None = None) -> list[dict]:
    """["axle_left: 0, half, tyre / 2"] -> each place with its point in mm and the formulas that put it there."""
    rows = []
    for text in _lines(given):
        name, colon, rest = text.partition(':')
        name, parts = name.strip(), [part.strip() for part in re.split(r',(?![^()]*\))', rest) if part.strip()]
        if not colon or not WORD.match(name) or len(parts) != 3:
            faults.append(f'Place "{text[:80]}" is written name: x, y, z, such as axle_left: 0, track / 2, tyre / 2.')
            continue
        if name in names or any(row['name'] == name for row in rows):
            faults.append(f'The name {name} is used twice.')
            continue
        point, formulas = [], []
        for part in parts:
            try:
                try:
                    row = calc_tools.run_steps([part], names)[0][0]
                    if row['_value'].dim != calc_tools.LENGTH and row['_value'].si:
                        raise calc_tools.CalcError(f'{part} is {calc_tools.words(row["_value"].dim)}, not a length: write its unit, such as 15 mm.')
                except calc_tools.CalcError:      # places are in mm, so a number without a unit is read so (a mouse planned with "mouse_l - 15" was refused twice, 2026-12-17)
                    if _in_mm(part) == part:
                        raise
                    try:
                        row = calc_tools.run_steps([_in_mm(part)], names)[0][0]
                    except calc_tools.CalcError:
                        row = None
                    if row is None or row['_value'].dim != calc_tools.LENGTH:
                        raise
                point.append(round(row['_value'].si * 1000, 6))
                try:
                    formula = calc_tools._mt(row['_tree'], names)
                except ValueError:
                    formula = ''
                formulas.append(formula if 'parameters.' in formula else f'{point[-1]:g} mm')
            except calc_tools.CalcError as error:
                faults.append(f'Place {name}: {error}')
                break
        if len(point) == 3:
            rows.append({'name': name, 'at_mm': point, 'formulas': formulas, 'text': ', '.join(f'{value:g}' for value in point) + ' mm'})
    typed: dict = {}
    for row in rows:
        for axis, value, formula in zip('xyz', row['at_mm'], row['formulas']):
            if value and 'parameters.' not in formula:
                typed.setdefault((axis, abs(value)), []).append(row['name'])
    for (axis, value), where in typed.items():
        if len(where) > 1:      # left and right typed apart: change one and the product is lopsided
            (faults if notes is None else notes).append(f'{" and ".join(where[:4])} are {"both" if len(where) == 2 else "all"} {value:g} mm along {axis}, typed as a number. If they belong together, make it one size.')
    return rows


def _read_checks(given, names: dict, unread: list) -> list[dict]:
    """["atan((tail - nose) / half_span) = 45 deg"]: both sides worked out; the ones that differ are contradictions in what was asked.
    One that is words ("the footprint front to back = 128.2 mm") cannot be worked out: it is left out and said so. It is an extra, and refusing the whole plan
    for it cost a model five minutes each time (the user, 2026-12-17)."""
    rows = []
    for text in _lines(given):
        label, colon, sums = text.rpartition(':')
        one, equals, other = (sums if colon else text).partition('=')
        if not equals:
            unread.append(text[:80])
            continue
        try:
            a, b = (calc_tools.run_steps([side.strip()], names)[0][0] for side in (one, other))
        except calc_tools.CalcError:
            unread.append(text[:80])
            continue
        if not calc_tools.same(a['_value'].dim, b['_value'].dim):
            unread.append(f'{text[:80]} ({a["text"]} against {b["text"]})')
            continue
        first, second = a['_value'].si, b['_value'].si
        rows.append({'text': label.strip() or text, 'one': a['text'], 'other': b['text'], 'agrees': abs(first - second) <= AGREES * max(abs(first), abs(second), 1e-12)})
    return rows


PART_FORM = 'Wheel: carries the load to the ground | has: rim, tyre, hub bore | needs: tyre_d, axle_d | at: wheel_left, wheel_right | made: moulded | group: Leg'

# How a part is made (the user, 2026-12-22: "a product may be a combination of parts with different process, like sheet metal, weldment, fastener,
# moulds"). A heater asked for by name came out as one solid of ABS. Each process: (what the parts list says, the skill that models it, the classes a
# part made so has at least one of (none: no check), how to start it).
MOULD = ('Geometry.Operations.ShellSolid', 'Geometry.Operations.DraftFaces', 'Geometry.Operations.DraftWall', 'Geometry.Solids.ExtrudeDrafted', 'Geometry.Solids.Rib', 'Geometry.Operations.Boss')
PROCESSES = {
    'sheet': ('Sheet metal', 'sheet-metal-part', ('Geometry.SheetMetal.',),
              'Start from Geometry.SheetMetal.BaseFlange (a sketched outline, the sheet thickness, the bend radius), put Geometry.SheetMetal.EdgeFlange and hems on its edges and '
              'cut holes through the sheet; Geometry.SheetMetal.FlatPattern shows it unfolded. One thickness throughout.'),
    'weldment': ('Welded frame', 'weldment', ('Geometry.Weldments.',),
                 'Sketch the centre lines, run Geometry.Weldments.StructuralMember (or FrameMember) sections along them with mitred or butted ends, then end caps, gussets, and '
                 'Geometry.Weldments.WeldBead where members meet. The frame is one part.'),
    'moulded': ('Moulded', 'moulded-part', MOULD,
                'Draw the outer shape, give the faces that leave the mould a draft (Geometry.Operations.DraftFaces), hollow it to one wall with Geometry.Operations.ShellSolid, '
                'add bosses for the screws and ribs, round every edge.'),
    'cast': ('Cast', 'moulded-part', MOULD,
             'As a moulded part with thicker walls: draft on the faces that leave the mould, even walls, generous fillets; the faces and bores that are machined after, last.'),
    'printed': ('3D printed', 'moulded-part', (),
                'Walls of one thickness, no overhang steeper than 45 degrees where it can be helped; no draft is needed.'),
    'machined': ('Machined', 'machined-part', (),
                 'Extrude the profile that shows most of it once, as from plate or bar, then cut pockets, bores and holes as a machinist would (Geometry.Hardware.IsoHoleSeries), '
                 'with chamfers on the edges.'),
    'turned': ('Turned', 'turned-part', ('Geometry.Solids.RevolveProfile', 'Geometry.Operations.FeatureRevolve', 'Geometry.Operations.RevolveCut'),
               'Sketch the half section with its steps, grooves and chamfers once and revolve it (Geometry.Solids.RevolveProfile); threads, flats and cross holes after.'),
    'bought': ('Bought', 'fasteners-and-standard-parts', (),
               'It is not designed here: draw only what the other parts meet, its outside at the catalogue size with its mounting holes, shaft or flange, or put in a '
               'standard part (Geometry.Hardware.StandardPart: bearings, pins, seals). Say which catalogue part it stands for in left_out when you know it.'),
}
MADE_WORDS = {'sheet': 'sheet', 'sheet metal': 'sheet', 'sheetmetal': 'sheet', 'bent': 'sheet', 'folded': 'sheet', 'pressed': 'sheet', 'stamped': 'sheet', 'laser cut': 'sheet',
              'weldment': 'weldment', 'welded': 'weldment', 'welded frame': 'weldment', 'frame': 'weldment',
              'moulded': 'moulded', 'molded': 'moulded', 'mould': 'moulded', 'mold': 'moulded', 'injection moulded': 'moulded', 'injection molded': 'moulded', 'plastic': 'moulded',
              'cast': 'cast', 'casting': 'cast', 'die cast': 'cast', 'printed': 'printed', '3d printed': 'printed', '3d print': 'printed', 'additive': 'printed',
              'machined': 'machined', 'milled': 'machined', 'cnc': 'machined', 'drilled': 'machined', 'turned': 'turned', 'lathe': 'turned',
              'bought': 'bought', 'purchased': 'bought', 'standard': 'bought', 'standard part': 'bought', 'off the shelf': 'bought', 'catalogue': 'bought', 'catalog': 'bought', 'buy': 'bought'}
FASTENER = re.compile(r'(?i)\b(?:screws?|bolts?|nuts?|washers?|rivets?)\b')


def made_key(text) -> str | None:
    """The process a plan line names, '' when it names none, None for a word that is no process."""
    words = ' '.join(str(text or '').lower().replace('-', ' ').replace('_', ' ').split())
    return '' if not words else MADE_WORDS.get(words) or MADE_WORDS.get(words.removesuffix(' part')) or None


def process_of(row: dict) -> tuple | None:
    """(parts list word, skill, classes, how) of a planned part, None when the plan does not say."""
    return PROCESSES.get(row.get('made') or '')


def _part_line(text: str) -> dict:
    """A part on one line, as the sizes, places and joins are written (PART_FORM). A model wrote its whole plan so and was refused (2026-12-17)."""
    first, *rest = text.split('|')
    name, _, what = first.partition(':')
    item = {'name': name.strip(), 'what': what.strip()}
    for piece in rest:
        key, colon, value = piece.partition(':')
        key = key.strip().lower()
        if colon and key in ('what', 'has', 'needs', 'at', 'group', 'made'):
            item[key] = value.strip()
        elif colon and key in ('process', 'made by', 'made from'):
            item['made'] = value.strip()
        elif piece.strip().lower() in ('form', 'form only', 'shape only'):
            item['form'] = True
        elif piece.strip() and not item['what']:
            item['what'] = piece.strip()
        elif colon and key == 'form':
            item['form'] = value.strip().lower() not in ('no', 'false', '')
    return item


def _read_parts(given, names: dict, places: list[dict], project: str, root, plan: dict | None, faults: list, notes: list | None = None) -> list[dict]:
    from mtstudio.studio.studio_naming import check_new_name
    notes = faults if notes is None else notes
    rows, spots = [], {row['name'] for row in places}
    forms: set = set()      # the outer shapes the parts after them are cut from
    called: set = set()
    written = (plan or {}).get('built') or {}
    if isinstance(given, str):
        try:
            given = json.loads(given)
        except ValueError:
            given = _lines(given)
    if isinstance(given, dict):
        given = [given] if 'name' in given else [{'name': name, **(row if isinstance(row, dict) else {'what': row})} for name, row in given.items()]
    items = []
    for item in given if isinstance(given, (list, tuple)) else []:
        if isinstance(item, str):
            try:
                item = json.loads(item)
            except ValueError:
                item = _part_line(item)
        if isinstance(item, dict):
            items.append(item)
    called |= {str(item.get('name') or '').strip() for item in items if item.get('form') not in (True, 'true', 'yes')}
    for item in items:
        name = str(item.get('name') or '').strip()
        if not re.match(r'^[A-Z][A-Za-z0-9_]*$', name):
            faults.append(f'Part {name[:40]!r}: a part is named like a file, a capital letter first (MainStrut).')
            continue
        if any(row['name'].lower() == name.lower() for row in rows):
            faults.append(f'The part {name} is listed twice. The same part in several places is one part with several places in at.')
            continue
        listed = lambda key: [str(part).strip() for part in (item.get(key) if isinstance(item.get(key), list) else re.split(r'[,;\n]', str(item.get(key) or ''))) if str(part).strip()]   # noqa: E731
        has, needs, at = listed('has'), listed('needs'), listed('at')
        there = (Path(root) / _path(root, project, name)).is_file() and name not in written
        if not str(item.get('what') or '').strip():
            faults.append(f'{name}: say what it does (what).')
        if not has and not there:
            faults.append(f'{name}: list what it has (has): the flanges, bores, lugs, ribs, holes and roundings a maker would have to make. With none it comes out as a block.')
        cut_from, needs = [need for need in needs if need in forms], [need for need in needs if need not in forms]
        after, needs = [need for need in needs if need in called and need != name], [need for need in needs if need not in called]      # drawn once it can be seen
        notes.extend(f'{name} needs {size}, which is not in sizes: give it a size of its own when you draw it.' for size in needs if size not in names)
        needs = [size for size in needs if size in names]
        faults.extend(f'{name} stands at {spot}, which is not in places.' for spot in at if spot not in spots)
        form = item.get('form') in (True, 'true', 'yes')
        made = made_key(item.get('made') or item.get('process'))
        if made is None:
            faults.append(f'{name}: made is how the part is made, one of {", ".join(PROCESSES)}; it says {str(item.get("made") or item.get("process"))[:40]!r}.')
            made = ''
        if made == 'bought' and FASTENER.search(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', name) + f' {item.get("what") or ""}'):      # BaseScrew: its words
            notes.append(f'{name}: screws, bolts, nuts, washers and rivets are not drawn as parts of the plan. Once the parts are in, assembly_fasten puts them through the holes.')
        if form:
            forms.add(name)
            if at:
                notes.append(f'{name} is a form, drawn in the product\'s own coordinates: its place is left out.')
            at = []
        for other in cut_from:      # the form's own sizes drive it inside this part too
            needs += [size for size in next(row['needs'] for row in rows if row['name'] == other) if size not in needs]
        if not there and name not in written:
            try:
                check_new_name(Path(root), _path(root, project, name))
            except ValueError as error:
                faults.append(str(error))
        rows.append({'name': name, 'what': ' '.join(str(item.get('what') or '').split())[:200], 'has': [part[:120] for part in has][:24], 'needs': needs, 'at': at,
                     'group': str(item.get('group') or '').strip()[:40], 'existing': there, 'form': form, 'cut_from': cut_from, **({'made': made} if made and not form else {}), **({'after': after} if after else {})})
    if len(rows) > MAX_PARTS:
        faults.append(f'{len(rows)} parts in one assembly is too many to build well: at most {MAX_PARTS}. Plan the largest group first, the others as assemblies of their own.')
    return rows


def _read_joins(given, parts: list[dict], notes: list) -> list[dict]:
    """["MainStrut bolted to Frame", "Wheel turns on Axle"] -> {part, how, to}. A line that names more is read as one join for each: "Refill slides in Tip and
    Barrel" (the user, 2026-12-17: "why do i always get this error"). A line that does not name two parts joins nothing and is noted; a part that nothing holds is
    the fault (_in_order)."""
    names, rows = {row['name'].lower(): row['name'] for row in parts}, []
    for text in _lines(given):
        found = [names[word.lower()] for word in re.findall(r'[A-Za-z_]\w*', text) if word.lower() in names]
        ends = list(dict.fromkeys(found))
        if len(ends) > 2 and (several := _several_joins(text, names)):
            rows.extend(row for row in several if row not in rows)
            continue
        if len(ends) != 2:
            seen = f'names only {ends[0]} from the parts list' if len(ends) == 1 else f'names {len(ends)} parts ({", ".join(ends)})' if ends else 'names no part from the parts list'
            notes.append(f'Join "{text[:80]}" {seen}. ' + ('Write one line for each two of them' if ends[2:] else 'It needs two, spelled as in parts') + ': Wheel turns on Axle.'
                          + ('' if ends[2:] or any(fault.startswith('Join ') and 'The parts are' in fault for fault in notes) else f' The parts are {", ".join(names.values())}.'))
            continue
        teeth = gear_trains.teeth_in(text, ends) if gear_trains.MESHES.search(text) else None
        if teeth:      # "Pinion (12) meshes with Wheel (36)"
            text = re.sub(r'\(?\b\d+\s*(?:t\b|teeth)?\)?', ' ', text, flags=re.I)
        how = re.sub(r'\s+', ' ', re.sub(rf'\b({re.escape(ends[0])}|{re.escape(ends[1])})\b', ' ', text, flags=re.I)).strip(' :,-')
        rows.append({'part': ends[0], 'how': how[:80] or 'on', 'to': ends[1], **({'teeth': teeth} if teeth else {})})
    return rows


def _several_joins(text: str, names: dict) -> list[dict]:
    """One sentence about three parts or more. "Spring sits around Refill inside Barrel": Spring sits around Refill, Spring inside Barrel. "LeftKey and RightKey
    set into Body": each of them set into Body. [] when it is only a list of parts, with no word of how."""
    spots = [spot for spot in re.finditer(r'[A-Za-z_]\w*', text) if spot.group().lower() in names]
    said = [names[spot.group().lower()] for spot in spots]
    between = [re.sub(r'\s+', ' ', text[one.end():two.start()]).strip(' .:,;-&+') for one, two in zip(spots, spots[1:])]
    between = [re.sub(r'^(and|or)\b\s*|\s*\b(and|or)$', '', words, flags=re.I).strip(' ,') for words in between]
    first = next((at for at, words in enumerate(between) if words), None)
    if first is None:
        return []
    rows, how = [], ''
    for to, words in zip(said[first + 1:], between[first:]):
        how = re.split(r'[,;]', words)[-1].strip() or how      # "Barrel back, pushes Refill": the words after the comma are about Refill; no words: as the one before
        rows += [{'part': part, 'how': how[:80], 'to': to} for part in dict.fromkeys(said[:first + 1]) if part != to]
    return rows


def _in_order(parts: list[dict], joins: list[dict], faults: list) -> list[dict]:
    """The parts as they are built: the first one is the base, then each part after one it joins. Parts that reach nothing are a fault."""
    shapes, parts = [row for row in parts if row.get('form')], [row for row in parts if not row.get('form')]
    if not parts:
        faults.append('A form is a shape to cut parts from: the plan needs the parts too.')
        return shapes
    reach = {row['name']: {join['to'] if join['part'] == row['name'] else join['part'] for join in joins if row['name'] in (join['part'], join['to'])} for row in parts}
    order, waiting = parts[:1], parts[1:]
    while waiting:
        there = {done['name'] for done in order}
        joined = [row for row in waiting if reach[row['name']] & there]
        ready = next((row for row in joined if set(row.get('after') or []) <= there), None)
        if ready is None and joined:
            ready = joined[0]
            if any(name in {row['name'] for row in waiting} for name in ready.get('after') or []) and not any(set(row.get('after') or []) <= there for row in waiting):
                faults.append(f'{", ".join(row["name"] for row in waiting if row.get("after"))} wait for each other in needs, so none of them can be drawn first. Leave a part out of needs where a shared size is enough.')
                break
            ready['after'] = [name for name in ready.get('after') or [] if name in there]      # it holds the part it wanted to see: drawn first all the same
        if ready is None:
            names = ', '.join(row['name'] for row in waiting)
            faults.append(f'{names}: nothing joins {"it" if len(waiting) == 1 else "them"} to {parts[0]["name"]} and the parts on it. Say in joins what holds {"it" if len(waiting) == 1 else "each one"}.')
            break
        order.append(ready)
        waiting.remove(ready)
    return shapes + order + waiting


_LENGTH = re.compile(r'(\d+(?:[.,]\d+)?)\s*(mm|cm|m|in)\b', re.I)
_TO_MM = {'mm': 1.0, 'cm': 10.0, 'm': 1000.0, 'in': 25.4}
_OVERALL = re.compile(r'height|width|depth|length|reach|diameter|overall|max|tall|wide|high', re.I)


def _web_overall(context: ToolContext, size_rows: list, check_rows: list) -> list[str]:
    """The overall sizes the web pages of this run state (a labelled size, or one in a page's title: "AROD 170 cm floor lamp") that no shared size or
    check of the plan comes within 3 % of. A lamp read as 1700 mm high was planned 1533 mm high, and its one check did not use the figure (2026-12-19)."""
    pages = list(((context.state.get('web') or {}).get('pages')) or []) + ([context.state['web_page']] if context.state.get('web_page') else [])
    read, seen = [], set()
    for page in pages:
        rows = [(str(row.get('name') or ''), f"{row.get('value')} {row.get('unit')}") for row in page.get('sizes') or [] if _OVERALL.search(str(row.get('name') or ''))]
        rows += [('in the title of ' + str(page.get('url') or 'a page')[:80], match.group(0)) for match in _LENGTH.finditer(str(page.get('title') or ''))]
        for label, text in rows:
            match = _LENGTH.search(text)
            if not match:
                continue
            value = float(match.group(1).replace(',', '.')) * _TO_MM[match.group(2).lower()]
            if value >= 300 and round(value) not in seen:      # an overall size, not a screw
                seen.add(round(value))
                read.append((f'{label}: {text}', value))
    planned = [float(match.group(1).replace(',', '.')) * _TO_MM[match.group(2).lower()]
               for text in [row.get('text') or '' for row in size_rows] + [str(row.get(key) or '') for row in check_rows for key in ('one', 'other')]
               for match in _LENGTH.finditer(text)]
    return [label for label, value in read if not any(abs(value - mine) <= 0.03 * value for mine in planned)]


def _sources_read(context: ToolContext) -> list[dict]:
    """The web pages this run read before planning, kept with the plan: its sizes came from them, and the finished product named none (2026-12-19)."""
    pages = list(((context.state.get('web') or {}).get('pages')) or []) + ([context.state['web_page']] if context.state.get('web_page') else [])
    out, seen = [], set()
    for page in pages:
        url = str(page.get('url') or '')
        if url and url not in seen:
            seen.add(url)
            out.append({'url': url, 'title': str(page.get('title') or '')[:120], 'sizes': [f"{row.get('name')} {row.get('value')} {row.get('unit')}" for row in page.get('sizes') or []][:8]})
    return out[:12]


def _make(context: ToolContext, product='', parts=(), sizes=(), places=(), joins=(), checks=(), questions=(), assumed=(), use='', motion=()):
    given = {'motion': motion, 'product': product, 'parts': parts, 'sizes': sizes, 'places': places, 'joins': joins, 'checks': checks, 'questions': questions, 'assumed': assumed, 'use': use}
    if open_part(context):
        raise ToolError(f'The part {open_part(context)} is open.', hint='product_finish first, then change the plan.')
    team = context.state.get('team')
    if team is not None and team.busy():
        raise ToolError(f'Other agents are drawing {", ".join(team.working())} from this plan.', hint='product_answer(sizes=["name = value"]) changes a shared size for all of them; product_build() waits for them.')
    home = _home(context)
    from mtstudio.harness import file_kind
    if not file_kind._is_model(home):
        raise ToolError('The open file is a document.', hint='file_start_new(kind="assembly", name="...") opens an assembly for the product.')
    project, earlier, faults, notes = _project(home), load(context.root, home.source_path), [], []      # a fault stops the plan; a note is told and the plan stands
    size_rows, names = _read_sizes(sizes, faults, notes)
    place_rows = _read_places(places, names, faults, notes)
    rows = _read_parts(parts, names, place_rows, project, context.root, earlier, faults, notes)
    if any(row['name'] == Path(home.source_path).stem for row in rows):
        faults.append(f'{Path(home.source_path).stem} is the assembly itself: give the part another name.')
    join_rows = _read_joins(joins, rows, loose := [])
    check_rows = _read_checks(checks, names, unread := [])
    wrong, proved = gear_trains.turning(join_rows, _lines(motion), {row['name'].lower(): row['name'] for row in rows})
    faults += wrong      # a train that gives another ratio, or turns the hour hand backwards, is a fault of the plan: found after the gears were drawn it costs them all
    notes += proved
    if not _lines(motion) and sum(bool(gear_trains.MESHES.search(row['how'])) for row in join_rows) > 1:
        notes.append(f'Gears mesh in this plan and it does not say what has to turn how. Give the teeth in joins ("Pinion (12) meshes with Wheel (36)") and the motion, {gear_trains.MOTION_FORM}: the ratio and the direction are then checked before anything is drawn.')
    stood = {spot for row in rows for spot in row['at']}
    idle = [row['name'] for row in place_rows if row['name'] not in stood]
    unplaced = [row['name'] for row in rows if not row['at'] and not row.get('form') and not row.get('cut_from') and not row.get('existing')]
    skin_first = not context.state.get('product_follow') and _follow_nothing(rows)      # parts of one curved skin are told to share an outer shape first: they are then cut from it where they are
    if idle and len(unplaced) > 1 and not skin_first:      # five places and no part at any of them: six parts drawn on top of each other at the origin, found when all were in (2026-12-19)
        faults.append(f'No part stands at {", ".join(idle[:6])}, and {", ".join(unplaced[:6])} have no place, so each would be drawn at the origin, one on top of the other. '
                      f'End the line of each part with its place: "... | at: {idle[0]}". Only the one body the others sit on is drawn where it is, without a place.')
    elif len(unplaced) > 1 and not place_rows and not skin_first:
        notes.append(f'{", ".join(unplaced[:6])} have no place, so each is drawn where it is in the product, and the plan does not say where that is. Give places (places: ["name: x, y, z"], then "| at: name" on the part), '
                     'or say in has where each one sits.')
    if len(rows) < 2:
        faults.append('A plan is for a product of several parts. For one part, draw it with the part tools.')
    else:
        before = len(faults)
        rows = _in_order(rows, join_rows, faults)
        (faults if len(faults) > before else notes).extend(loose)      # why a part is held by nothing, or a line that was not needed
    if any(not row['what'] or not row['has'] and not row['existing'] for row in rows) or not rows:
        faults.append(f'A part is written on one line: "{PART_FORM}".')
    if faults:
        raise ToolError('The plan is not ready: ' + ' '.join(f'({number}) {text}' for number, text in enumerate(faults[:11] + faults[11:][-1:], 1)),
                        hint='Put only these right and keep the rest as it is, then send the whole plan again. Nothing was shown to the person yet.')
    if not context.state.get('product_follow') and (loose_skin := _follow_nothing(rows)):      # once, before the person is asked to agree to it
        context.state['product_follow'] = True
        raise ToolError(loose_skin, hint='Put the outer shape first in parts, as a form: "Outside: the whole outer shape, solid, no openings | has: palm hump, thumb wing, sloped nose | needs: body_l, body_w, '
                                         'body_h | form". Name Outside in needs of every part that shares its skin: the shell is it made hollow, a button or cover is it kept inside an outline. '
                                         'Keep the rest of the plan as it is and send it whole.')
    if not earlier and not context.state.get('product_blocks') and (plain := _only_blocks(rows)):
        context.state['product_blocks'] = True
        raise ToolError(plain, hint='Think of the real thing taken apart on a table. Say what each part is shaped like and what has to be made in it; give a curved product its outer shape as a form. '
                                    'Then send the whole plan again. If it really is made of plain pieces (a shelf, a crate), send it as it is: this is said once.')
    if not context.state.get('product_web_sizes') and (unmet := _web_overall(context, size_rows, check_rows)):
        context.state['product_web_sizes'] = True      # said once: the plan may differ on purpose
        raise ToolError(f'The pages you read give {"; ".join(unmet[:4])}, and no size or check of the plan comes to that.',
                        hint='Add a check that works it out from the shared sizes, as in checks=["height: base_h + stem_h + arm_d / 2 = total_h"] with total_h the figure read, '
                             'or say in assumed why the product differs. Keep the rest of the plan as it is and send it whole. This is said once.')
    apart = [row for row in check_rows if not row['agrees']]
    asked = _questions(questions)
    if apart and not asked:
        raise ToolError('What was asked for does not agree with itself: ' + '; '.join(f'{row["text"]}: {row["one"]} against {row["other"]}' for row in apart) + '.',
                        hint='If you misread it, correct the sizes. If the request itself says both, put it to the person in questions, with the choices.')
    ask = _asker(context, again='Call product_state() to wait for the answer.')
    asked += [] if earlier or context.state.get('product_works') else _what_works(context, product, use, asked)
    if asked and ask is not None and not context.state.get('product_asked'):
        context.state['product_pending'] = given      # product_state waits with these words: an outside agent need not write the plan again
        said = ask(asked[:3])
        context.state.update(product_asked=True, product_works=True)
        context.state.pop('product_pending', None)
        if said is not None:
            return result({'agreed': False, 'answers': said, 'next': 'Put these answers into the plan and send the whole plan again, without the questions.'}, [source('model', home.source_path)])
    plan = {'product': ' '.join(str(product or Path(home.source_path).stem).split())[:120], 'approved': False, 'parts': rows, 'sizes': size_rows, 'places': place_rows, 'joins': join_rows,
            'checks': check_rows, **({'motion': _lines(motion)[:12]} if _lines(motion) else {}), 'use': ' '.join(str(use or '').split())[:500], 'assumed': [text[:200] for text in _lines(assumed)][:12] + [f'{row["text"]}: {row["one"]} against {row["other"]}, not settled' for row in apart],
            'built': (earlier or {}).get('built') or {}, 'sources': _sources_read(context) or (earlier or {}).get('sources') or []}
    _keep(context, plan)
    same = bool(earlier and earlier.get('approved') and {row['name'] for row in earlier['parts']} == {row['name'] for row in rows})   # agreed already: a size or a note changed
    real = [row for row in rows if not row['form']]
    count = sum(max(1, len(row['at'])) for row in real)
    if ask is not None and not same:
        context.state['product_pending'] = given
        said = ask([{'text': f'This is the plan for {plan["product"]}: {len(real)} different parts, {count} in all, each in its own file{", cut from one shared outer shape" if len(real) < len(rows) else ""}. Build it?', 'options': [YES, NO]}], view(context.root, home, plan))
        context.state.pop('product_pending', None)
        if said is not None and YES.lower() not in said.lower():
            return result({'agreed': False, 'answers': said, 'next': 'The person did not agree to this plan. If they said what to change, change it and send the whole plan again; '
                           'if they only stopped it, make no more calls and ask in one sentence what they want changed.'}, [source('model', home.source_path)])
        plan['agreed_by'] = 'the person' if said is not None else 'nobody answered: built on as planned'
    _into_assembly(home, plan)
    plan['approved'] = context.state['product_used'] = True
    _keep(context, plan)
    spare = sorted(_spare(plan))
    return result({'agreed': True, 'build_order': [row['name'] for row in rows], 'first': rows[0]['name'],
                   **({'left_out_of_the_assembly': f'{", ".join(spare)}: no part, place or other size uses them. A part that should follow one needs it in needs: send the plan again with that.'} if spare else {}),
                   **({'noted': notes[:12]} if notes else {}),
                   **({'checks_left_out': unread + ['These are words, not sums of the sizes, so nothing was worked out. The plan stands without them.']} if unread else {}),
                   'next': 'The sizes and places are in the assembly. ' + ((team.how(plan) if team is not None else '') or f'Build the parts one at a time in this order: product_part(name="{rows[0]["name"]}"), draw it, product_finish().')},
                  [source('model', home.source_path)])


def _asker(context: ToolContext, again: str = ''):
    """How the person is asked here: on the card of a build in the Chat, in the Studio window for an agent outside it; None where nobody is there to ask."""
    if (ask := context.state.get('ask_person')) is not None:
        return lambda rows, product=None: ask(rows)
    if not context.state.get('outside_rules'):
        return None
    from mtstudio.harness import outside_questions
    return lambda rows, product=None: outside_questions.ask(context, rows, product, **({'again': again} if again else {}))


WORKS = re.compile(r'(?i)\b(working|works|functional|functioning|fully|precis\w*|accura\w*|high[- ]quality|realistic)\b')
WORKS_ASKS = [{'text': 'What should it do when it is finished?', 'options': ['Move like the real thing in the model', 'Look right, nothing has to move', 'Be made and work as a real object']},
              {'text': 'How closely must its parts fit?', 'options': ['3D printed, about 0.2 mm play', 'Machined, 0.01 to 0.05 mm play', 'Only the looks matter']}]


def _what_works(context: ToolContext, product, use, asked: list) -> list[dict]:
    """A request for a "working" or "precise" product is asked what that means before anything is planned on a guess: "a working watch, 1 mm precision" was built as a
    watch to look at, and every wheel jammed (2027-01-02)."""
    words = ' '.join(str(text or '') for text in (context.state.get('request'), product, use))
    return [] if asked or not WORKS.search(words) else [dict(row) for row in WORKS_ASKS]


BLOCK = re.compile(r'(?i)^\s*(?:(?:a|an|one|two|three|four|\d+|the|outer|main|flat|plain|simple|small|thin|rectangular)\s+)*(?:box|block|plate|slab|cuboid|rectangle|cylinder|disc|disk)(?:es|s)?\b')


FOLLOWS = re.compile(r'(?i)\b(?:follow(?:s|ing)?|match(?:es|ing)?|flush with|continu(?:es|ing)|same (?:curve|skin|surface) as|curved (?:cap|face|cover|panel|plate)|curves? of)\b')


def _follow_nothing(rows: list[dict]) -> str:
    """What to say of a plan with two parts or more that follow a curved outside no part gives. A model planned "a curved cap that follows the shell" for both buttons of a
    mouse, and nothing for them to follow: each would be drawn by itself and none would fit (2026-12-17). '' when there is a form, or fewer than two."""
    if any(row['form'] for row in rows):
        return ''
    found = [(row['name'], text) for row in rows if not row['existing'] for text in row['has'] if FOLLOWS.search(text)]
    names = list(dict.fromkeys(name for name, _ in found))
    return (f'{", ".join(names[:8])} share a curved outside ("{found[0][1]}"), and the plan has no outer shape they can be cut from. Drawn one by one they will not fit each other.') if len(names) > 1 else ''


def _only_blocks(rows: list[dict]) -> str:
    """What to say of a plan whose parts are mostly one plain box, plate or cylinder each: six of them were built, checked and mated as a mouse (2026-12-17). '' when it is no such plan."""
    real = [row for row in rows if not row['form'] and not row['existing']]
    plain = [row['name'] for row in real if (shape := _to_make(row)) and BLOCK.match(shape[0]) and len(shape) < 3]
    if len(real) < 3 or any(row['form'] for row in rows) or len(plain) * 2 <= len(real):
        return ''
    return f'{len(plain)} of the {len(real)} parts are planned as one plain box, plate or cylinder: {", ".join(plain[:8])}. Built like that, the product will look like blocks and not like the real thing.'


DRAWS = ('part.sketch', 'part.extrude', 'part.component')
SHAPES = ('Geometry.Solids.', 'Geometry.Sketches.')
WHOLE = re.compile(r'(?i)\b(?:all|every|each)\s+(?:of\s+)?(?:(?:its|the|their)\s+)?(?:\w+\s+)?(?:parts?|components?|pieces)\b'
                   r'|\b(?:whole|complete|entire|full)\s+(?:product|machine|vehicle|car|aircraft|airplane|engine|device)\b')


def wants_product(task: str, draft=None) -> bool:
    """Does the request ask for a product with its parts ("the mouse with all its parts")? Then it is planned before anything is drawn. So is anything
    asked of an empty assembly: "Build a DeLonghi HCM2030 Room Heater" in a new assembly came out as one solid of ABS (2026-12-22)."""
    if WHOLE.search(str(task or '')):
        return True
    if draft is None or getattr(draft, 'kind', 'model') != 'model':
        return False
    from mtstudio.harness import design_agent
    from mtstudio.harness.file_kind import kind_of
    return kind_of(draft) == 'assembly' and design_agent._empty(draft)


def check_place(tool_id: str, context: ToolContext, args: dict) -> None:
    """While an agreed plan has parts left and none is open, a shape drawn now would be a loose body in the assembly. A model drew all nine parts of a mouse
    so and then had nothing to mate (the user, 2026-12-17)."""
    draws = tool_id in DRAWS or tool_id == 'draft.insert' and any(str(value).startswith(SHAPES) for value in args.values())
    if context.state.get('product_wanted') and not context.state.get('product_used') and not open_part(context) and (draws or tool_id == 'file.kind' and args.get('kind') == 'part'):
        from mtstudio.harness import design_agent
        if design_agent._empty(_home(context)) and load(context.root, _home(context).source_path) is None:
            raise ToolError('The request is for a product with its parts, so it is an assembly, and it is planned before anything is drawn.',
                            hint='Send product_plan next: the sizes, every part, where each stands and what joins them (skill design-architecture has a whole example).', steer=True)
    if not context.state.get('product_used') or open_part(context) or not draws:
        return
    waiting = left(context.root, _home(context))
    if waiting:
        raise ToolError(f'No part of the plan is open, so this would be a loose body in the assembly. Parts not in it yet: {", ".join(waiting)}.',
                        hint=f'product_part(name="{waiting[0]}") opens it in its own file: draw it there, then product_finish().', steer=True)


def _used_names(plan: dict) -> set:
    text = ' '.join([*(row['formula'] for row in plan['sizes']), *(formula for row in plan['places'] for formula in row['formulas'])])
    return set(re.findall(r'parameters\.(\w+)', text))


def _spare(plan: dict) -> set:
    """Sizes of the plan that drive nothing. They stay in the plan and out of the assembly: the lead of a pen spent minutes at the end removing four (2026-12-17)."""
    spare, rows = set(), plan['sizes']
    while True:      # one used only by a size that is spare itself is spare too
        used = {name for row in plan['parts'] for name in row['needs']} | _used_names({**plan, 'sizes': [row for row in rows if row['name'] not in spare]})
        more = {row['name'] for row in rows} - used
        if more == spare:
            return spare
        spare = more


def _questions(given) -> list[dict]:
    rows = []
    for item in given if isinstance(given, (list, tuple)) else [given] if given else []:
        if isinstance(item, str) and item.strip().startswith('{'):
            try:
                item = json.loads(item)
            except ValueError:
                pass
        if isinstance(item, str) and item.strip():
            text, bar, options = item.partition('|')
            item = {'text': text.strip(), 'options': [option.strip() for option in options.split('|')] if bar else []}
        if isinstance(item, dict) and str(item.get('text') or '').strip():
            rows.append({'text': item['text'], 'options': item.get('options') or []})
    return rows[:3]


def _into_assembly(home, plan: dict) -> None:
    """The skeleton: the shared sizes as the assembly's parameters and the places as named points, which the parts are then placed on."""
    from mtstudio.harness import file_kind
    if file_kind.role_of(home.source) != 'Assembly':
        home.apply('document.properties.set', {'values': {'role': 'Assembly'}})
    have, modules = {row['name'] for row in home.parameters}, {row['name'] for row in home.modules}
    spare = _spare(plan) if plan.get('parts') else set()      # without parts it is only the sizes that changed
    try:
        for row in plan['sizes']:
            if not row['type'] or row['name'] in spare and row['name'] not in have:
                continue      # an area or a pressure: kept in the plan, not a size of the model
            if row['name'] in have:
                home.apply('parameter.edit', {'name': row['name'], 'default': row['formula']})
            else:
                home.apply('parameter.add', {'name': row['name'], 'type': row['type'], 'default': row['formula']})
        for row in plan['places']:
            inputs = dict(zip('xyz', row['formulas']))
            if row['name'] in modules:
                home.apply('module.edit', {'name': row['name'], 'bindings': inputs})
            else:
                home.apply('module.insert', {'class': 'Geometry.Points.PointXYZ', 'name': row['name'], 'bindings': inputs})
    except ValueError as error:
        raise ToolError(f'The plan could not be written into the assembly: {error}', hint='Correct that size or place and send the whole plan again.') from error


def _put_back(context: ToolContext, home, plan: dict) -> None:
    """The skeleton and the finished parts again, when the assembly has none of them: the Studio stopped before its unsaved work was kept, and every part
    after that was refused with "no value called wheel_axis" (2026-12-17). An assembly that still has some of it is the person's, and stays as it is."""
    if not plan.get('approved'):
        return
    sizes, modules = {row['name'] for row in home.parameters}, {row['name'] for row in home.modules}
    if any(row['name'] in sizes for row in plan['sizes'] if row['type']) or any(row['name'] in modules for row in plan['places']):
        return
    _into_assembly(home, plan)
    built = plan.get('built') or {}
    for row in plan['parts']:
        if row['name'] in built and not row.get('form'):
            placed = _place(context, home, plan, row, None)
            if not _gaps(plan, row):
                _hold(context, plan, row, placed)


# ---- one part at a time ---------------------------------------------------------------------------------------------------------------
def _part(context: ToolContext, name: str, aside: str = ''):
    from mtstudio.harness.file_kind import pointer
    from mtstudio.harness.file_tools import _starter
    if open_part(context) and str(aside or '').strip() and open_part(context) != name:
        set_aside(context, aside)
    if open_part(context):
        raise ToolError(f'The part {open_part(context)} is still open.', hint='product_finish() checks and saves it; then open the next one. Cannot get it right? product_part(name="...", aside="why") leaves it for later.')
    plan, home = _plan(context), _home(context)
    row, project, team = _row(plan, name), _project(home), context.state.get('team')
    if team is not None:
        team.check_part(plan, row)
    _put_back(context, home, plan)
    relative = _path(context.root, project, row['name'])
    text, made = _on_disk(context.root, relative), (plan.get('built') or {}).get(row['name']) or {}
    if text is not None and not made and text == _starter('part', row['name']):      # the empty file of a part that was open when the Studio stopped
        (Path(context.root) / relative).unlink()
        text = None
    if text is not None and not made:
        raise ToolError(f'{relative} is a file of the person, so it is used as it is.', hint=f'Put it in with draft_insert(class="{_class(context.root, project, row["name"])}").')
    if text is not None and _hash(text) != made.get('hash'):
        raise ToolError(f'{relative} was changed since it was built, so it is not opened here.', hint='Tell the person: they can change it in its own window, or ask for a part with another name.')
    begun = (plan.get('begun') or {}).get(row['name'])      # what an earlier build had of it when it was stopped
    if text is None:      # the commands that edit a model need its file: an empty part, taken away again when it is never finished (close)
        from mtstudio.studio.studio_server import create_file
        text = _starter('part', row['name'])
        try:
            create_file(Path(context.root), relative, text)
        except (ValueError, OSError) as error:
            raise ToolError(f'{row["name"]} could not be opened: {error}', hint='Plan it under another name.') from error
        context.state['product_empty'] = (relative, _hash(text))
    draft = Draft(context.root, relative, text)
    if begun:
        draft.source = begun
        draft.refresh()
    sizes = {size['name']: size for size in plan['sizes']}
    try:
        for need in row['needs']:
            if sizes[need]['type'] and need not in {item['name'] for item in draft.parameters}:
                draft.apply('parameter.add', {'name': need, 'type': sizes[need]['type'], 'default': sizes[need]['text']})
    except ValueError as error:
        _drop_empty(context)
        raise ToolError(f'{row["name"]} could not be opened: {error}') from error
    shapes = {}
    for form in row.get('cut_from') or []:
        if form not in (plan.get('built') or {}):
            _drop_empty(context)
            raise ToolError(f'{name} is cut from {form}, which is not built yet.', hint=f'product_part(name="{form}") first.')
        shapes[form] = module = form[0].lower() + form[1:]
        if module in {item['name'] for item in draft.modules}:
            continue
        try:
            draft.apply('module.insert', {'class': _class(context.root, project, form), 'name': module, 'expose': True,
                                          'bindings': {need: f'parameters.{need}' for need in _row(plan, form)['needs'] if sizes[need]['type']}})
        except ValueError as error:
            _drop_empty(context)
            raise ToolError(f'{form} did not go into {name}: {error}') from error
    draft.start = len(draft.script)
    context.state.update(product_home=home, product_part=row['name'], product_used=True, draft=draft)
    context.state.pop('evaluation', None)
    _show(context, plan)
    spots = {place['name']: place['text'] for place in plan['places']}
    near = []
    for join in plan['joins']:
        if row['name'] in (join['part'], join['to']):
            other = _boxes(plan, _row(plan, join['to'] if join['part'] == row['name'] else join['part']))
            here = next((place['at_mm'] for place in plan['places'] if place['name'] in row['at'][:1]), [0.0, 0.0, 0.0])
            neighbour = _row(plan, join['to'] if join['part'] == row['name'] else join['part'])
            near.append({'join': f'{join["part"]} {join["how"]} {join["to"]}',
                         **({neighbour['name']: f'not drawn yet: {neighbour["what"]}. It has: {"; ".join(neighbour["has"])}. It stands at {", ".join(spots[spot] for spot in neighbour["at"]) or "its place in the product"}.',
                             'sizes_you_share': [size for size in row['needs'] if size in neighbour['needs']]} if not other else {}),
                         **({'it_reaches_mm': [', '.join(f'{axis} {box[k] - here[k]:g} to {box[k + 3] - here[k]:g}' for k, axis in enumerate('xyz')) for box in other[:4]]} if other else {})})
    return result({'part': row['name'], 'file': relative, 'what': row['what'], 'must_have': row['has'], **_process_note(row),
                   'sizes': {need: sizes[need]['text'] for need in row['needs']}, 'stands_at': {spot: spots[spot] for spot in row['at']} or 'drawn where it is in the product',
                   **({'cut_from': {module: f'the solid {module}.body, {(plan["built"][form] or {}).get("size", "")}, already in this file in the product\'s coordinates' for form, module in shapes.items()},
                       'how': 'Cut this part out of it, so its outside follows the form. A button or a cover: Geometry.Boolean.BooleanIntersection of the form with an extruded outline. A half: TrimByPlane. '
                              'A wall: put the same form in once more, smaller by two walls (body_w = parameters.body_w - 2 * parameters.wall), move it one wall inward with TranslateSolid and take it away with '
                              'BooleanDifference; ShellSolid does it in one step when the form has no thin or sharp edge. Leave the form itself as it is.'} if shapes else {}),
                   'joins': near, **({'note': 'it_reaches_mm is the box of a part that is built already, seen from the origin of this one: draw this one to meet it.'} if any('it_reaches_mm' in item for item in near) else {}), **pointer(context, 'part'),
                   **({'begun': 'An earlier build had started it: draft_state shows what is there.'} if begun else {}),
                   'next': ('Draw the whole outer shape as one closed solid in the product\'s own coordinates, curved as the real thing is (Geometry.Solids.LoftOptions through sketches). The parts are cut from it; it is not a part itself. ' if row.get('form')
                            else 'Draw it at its own origin: the assembly puts the origin at its place. ' if row['at'] else 'Draw it in the product\'s own coordinates: it is not moved. ')
                   + 'Its sizes are parameters of this file (parameters.name); use them, so the part follows the assembly. One solid, with everything in must_have. Then product_finish().'},
                  [source('model', relative)])


def _process_note(row: dict) -> dict:
    """What opening a part says of how it is made: the process, the skill to read first and how to start, or that the plan does not say."""
    if row.get('form'):
        return {}
    found = process_of(row)
    if found is None:
        return {'made': f'The plan does not say how {row["name"]} is made. Decide it ({", ".join(PROCESSES)}), read that skill with skill_read, and send '
                        'the plan again with made: in its line if the process changes what it has.'}
    word, skill, _, how = found
    return {'made': word, 'read_first': f'skill_read(name="{skill}"): how a {word.lower()} part is modelled', 'start_with': how}


MADE_BY = 'made_by'
ONE_SOLID = re.compile(r'(?m)^\s*output\s+Solid\s+\w+\s+source\s+steps\.([\w.]+)\s*;')


def _mark_made(draft, row: dict) -> str:
    """Put the part's process on its solid as the property Process (Geometry.Operations.SetProperty), so the bill of materials lists it: the source
    then, or '' when the plan says no process or the part is not one solid output (pieces grouped in components keep their own)."""
    found = process_of(row)
    outputs = ONE_SOLID.findall(draft.source)
    if found is None or len(outputs) != 1 or re.search(r'output\s+List<Solid>', draft.source):
        return ''
    value = f'"{found[0]}"'
    try:
        if any(item.get('name') == MADE_BY for item in draft.modules):      # opened again: the plan may say another process now
            draft.apply('module.edit', {'name': MADE_BY, 'bindings': {'value': value}})
        elif not outputs[0].startswith(MADE_BY + '.'):
            draft.apply('module.insert', {'class': 'Geometry.Operations.SetProperty', 'name': MADE_BY,
                                          'bindings': {'solid': outputs[0], 'name': '"Process"', 'value': value}})
    except ValueError:      # the part is saved as it is: the property is a label, not its shape
        return ''
    return draft.source if ONE_SOLID.findall(draft.source) == [f'{MADE_BY}.solid'] else ''


def _shape_steps(draft) -> int:
    """The steps that shape the part. A loft is worth its sections: one step through eight outlines is a curved body, not a block. A step that reads one outline is
    worth the edges that outline has beyond a rectangle: the tip of a pen is one turned outline with its cone, bores and spigot in it (2026-12-17)."""
    edges = {row['name']: len(re.findall(r'"(?:line|arc|tangentarc|spline|ellipse|circle|polyline)\b', str((row.get('bindings') or {}).get('entities') or ''))) for row in draft.modules}
    made = [row.get('bindings') or {} for row in draft.modules if row.get('class') and not any(word in str(row['class']) for word in NO_SHAPE)]
    return sum(max(1, str(inputs.get('profiles') or '').count(','), edges.get(str(inputs.get('profile') or '').split('.')[0], 0) - 3) for inputs in made)


NOT_A_SHAPE = re.compile(r'(?i)^\s*(?:(?:the\s+)?(?:overall\s+)?(?:thickness|length|width|height|diameter|radius|size|depth|axis|colou?r|material)\b|(?:set|placed|stands|sits|mounted|fixed|glued)\s+(?:in|into|on|at)\b)')


def _to_make(row: dict) -> list[str]:
    """What the plan lists that is something to make. "thickness shell_t" and "axis along X" are no features: four parts of a mouse were turned back for them (2026-12-17)."""
    return [] if row.get('form') else [text for text in row['has'] if not NOT_A_SHAPE.match(text)]


def _finish(context: ToolContext, left_out='', pieces=1):
    from mtstudio.harness import build_quality, part_grade
    from mtstudio.harness.part_tools import _draft_solids
    name = open_part(context)
    if not name:
        raise ToolError('No part is open.', hint='product_part(name="...") opens one; product_state() shows what is left.')
    plan, home, draft = _plan(context), _home(context), context.state['draft']
    row, project = _row(plan, name), _project(home)
    from mtstudio.harness.class_schema import check_mt
    if refused := check_mt(draft.source, context.root):      # the class rules every library model meets: an Arm was saved with a Cylinder given radius 0 m and a diameter (floor lamp, 2026-12-19)
        raise ToolError(f'{name} has calls the class rules refuse: ' + '; '.join(refused[:4]) + ('.' if len(refused) <= 4 else f'; and {len(refused) - 4} more.'),
                        hint='Mend each of those steps, then product_finish() again. A part that breaks them is not saved.')
    try:
        solids = _draft_solids(context)
        warnings = [str(item.get('message') if isinstance(item, dict) else item)[:200] for item in context.state['evaluation'][1].built()[1]]
    except ToolError as error:
        raise ToolError(f'{name} has no body yet.', hint='Draw it with part_sketch and part_extrude (or a revolve, loft, sweep), then finish it.') from error
    except Exception as error:   # noqa: BLE001  (a build error is the agent's to mend)
        raise ToolError(f'{name} does not build: {error}', hint='Mend that step, then product_finish() again.') from error
    refused = context.state.setdefault('product_refused', {})      # part -> (its source, left_out) when it was last sent back
    same, reason = refused.get(name, ('',))[0] == draft.source, str(left_out or '').strip()
    again = same and (not reason or reason == refused[name][1])      # sent again with nothing mended and nothing said: all of it stands. 8 parts of the watch were saved that way, one 169 mm3 inside another (user, 2027-01-02)
    checks = []      # (what was found, what to do): told together in one answer, where each used to cost a call of its own (23 of 49 finishes of the watch, 2027-01-02)
    if warnings and ((name, *warnings) not in context.state.setdefault('product_warned', set()) or (again and not reason)):      # said once: a spring was refused for "it can buckle without a rod" with its rod in the plan (2026-12-17)
        context.state['product_warned'].add((name, *warnings))
        checks.append((f'{name} builds with a remark: ' + ' '.join(warnings[:3]), 'Mend the remark if it is a fault; if it is as it should be, it is kept with the part.'))
    try:
        pieces = max(1, int(str(pieces or 1).strip()))
    except ValueError:
        pieces = 1
    loose = False
    grouped = any(str(item.get('class') or '') == 'Geometry.Assembly.Component' for item in draft.modules)
    if len(solids) > 1 and not grouped:      # pieces=4 saved an Arm of four loose bodies, two of them touching nothing (floor lamp, 2026-12-19)
        apart = ('ask the lead with product_ask to plan them as a part of their own' if context.state.get('crew') is not None
                 else 'make them a part of their own in the plan, or group them with part_component and then product_finish(pieces=N)')
        checks.append((f'{name} is {len(solids)} separate solids.', 'Join them with part_join so it is one part: bodies that should touch must overlap a little first. '
                        f'Pieces that really stay loose (a pair of washers, pieces with a fit gap): {apart}. It is not saved until then.'))
        loose = True
    elif len(solids) != pieces:
        checks.append((f'{name} is {len(solids)} separate solids, and pieces says {pieces}.', f'Say pieces={len(solids)} if every piece is meant, or join the ones that belong together with part_join. It is not saved until then.'))
        loose = True
    told = context.state.setdefault('product_told', set())
    if (name not in told or again) and not loose:      # once: what the plan lists against what was made, and how it is built
        told.add(name)
        steps, words = _shape_steps(draft), []
        found = process_of(row)
        if found and found[2] and not any(str(item.get('class') or '').startswith(found[2]) for item in draft.modules):      # a heater's case planned as sheet, drawn as an extrude
            words.append(f'{name} is planned as {found[0].lower()} and has no {found[0].lower()} step. {found[3]} If it is really made another way, change made: in the plan.')
        if steps < len(listed := _to_make(row)) and not str(left_out or '').strip() and row.get('made') != 'bought':      # a bought part is drawn as its outside only
            words.append(f'The plan gives {name} {len(listed)} features and it has {steps} shape step{"" if steps == 1 else "s"}. Go through them: {"; ".join(listed)}. Add what is missing, or name in left_out what you leave out and why.')
        card = build_quality.of_draft(draft, edits=len(draft.script), created=True, seconds=20.0)
        grave = build_quality.new_faults(card, ('high',))      # the small things are judged on the whole product at the end: a lecture on each of 19 parts was a call wasted on each (2026-12-17)
        dead = [name for item in build_quality.new_faults(card, ('medium',)) if item['kind'] == 'unused-parameter' for name in item['where']] if row.get('form') else []
        if dead:      # the height of a mouse's form was typed, so the smaller copy that hollowed the shell was as tall as the shell: an open palm nobody saw (2026-12-17)
            words.append(f'{", ".join(dead)} of {name} changes nothing: its shape has that number typed in. Parts make a smaller copy of {name} to hollow themselves, so every size must drive it: '
                         f'write parameters.{dead[0]} where the number stands.')
        idle = [] if row.get('form') else [size for item in build_quality.new_faults(card, ('medium',)) if item['kind'] == 'unused-parameter' for size in item['where']]
        if idle:      # seven parts of a watch had sizes nothing read, and nobody was told: changing one in the assembly did nothing (2027-01-02)
            words.append(f'Nothing in {name} uses {", ".join(idle[:6])}: changing {"it" if len(idle) == 1 else "one"} does nothing. Write parameters.{idle[0]} where its number stands, or take it out.')
        if grave:
            words.append('Mend this first: ' + ' '.join(build_quality.line(row) for row in grave[:3]))
        if words:
            checks.append((' '.join(words), ''))
    box, crew = [round(value * 1000, 3) for value in part_grade._box(solids)], context.state.get('crew')      # crew: one of several agents that draw the parts (product_team.py)
    relative, text = _path(context.root, project, name), draft.source
    now = _plan(context)
    now.setdefault('built', {})[name] = {'box_mm': box}
    context.state.pop('product_large', None)
    beside = _beside(context, now, row, solids)      # against the parts that are built, on their real shapes, while this one is still open
    joined = {join['to'] if join['part'] == name else join['part'] for join in plan['joins'] if name in (join['part'], join['to'])}      # a pin through a bore, a press fit: meant
    large = context.state.get('product_large') or {}
    unnamed = [other for other in re.findall(rf'{re.escape(name)} and (\w+) run into each other', ' '.join(beside))
               if (other not in joined or other in large) and other.lower() not in str(left_out or '').lower()]
    every = {(name, re.sub(r'-?\d[\d.e+-]*', '#', text.split(' Seen from')[0])): text for text in beside or (_gaps(now, row) if crew is not None else [])}
    parts = [other['name'] for other in now['parts'] if other['name'] != name]
    explained = {key for key, text in every.items() if any(re.search(rf'\b{re.escape(other)}\b', text.split(' Seen from')[0]) and re.search(rf'\b{re.escape(other)}\b', reason, re.I) for other in parts)}
    found = [text for key, text in every.items() if key not in told or (again and key not in explained)]      # each fault is said once; one that came with the mending is new, and said too
    told.update(every)
    if found:
        checks.append((' '.join(text if text.endswith('.') else text + '.' for text in found) if beside else '; '.join(found) + '.',
                       'Those parts are built and stand where the plan puts them; what you need to know of them is in this message, so do not open or study them. '
                       'If this part is turned, too long, too short or stands wrong, mend it now, in a few steps, without starting again. If the other part or a place in the plan is wrong, leave it'
                       + (' and say so in left_out: the lead is told.' if crew is not None else ': mend that one after this is saved.')))
    clash = bool(unnamed) and crew is None      # a part agent's clash goes to the lead as did_not_fit_when_saved; one agent drawing all must say why. A clash saved without a word: Bulb went in 13,100 mm3 inside the Arm on its second finish (floor lamp, 2026-12-19)
    if clash:
        why = (f'To save it with a clash left in, say in left_out which part is wrong and why, naming {" and ".join(unnamed)}: '
               'product_finish(left_out="... runs into ' + unnamed[0] + ' because ..."). The clash is then kept with the part and the lead is told.')
        still = [other for other in unnamed if f'{name} and {other} run into' not in ' '.join(found)]
        checks.append((f'{name} still runs into {", ".join(still)}.' if still else '', why))
    if checks:
        refused[name] = (draft.source, reason)
        keep = [] if loose or clash else ['Mend it, or keep it as it is with the reason: product_finish(left_out="... is right as it is because ..."). Sent again with no change and no reason, it is not saved.']
        raise ToolError((f'{name} has not changed since it was sent back, and no reason was given. ' if again else '') + ' '.join(text for text, _ in checks if text), steer=True,
                        hint=' '.join([*(hint for _, hint in checks if hint), *keep]))
    unsettled = _large_kept(context, name, draft.source, large, reason) if large and crew is None else ''
    warnings += [unsettled] if unsettled else []
    refused.pop(name, None)
    text = _mark_made(draft, row) or text      # the parts list says how each part is made
    with changing(context.root, home.source_path) as plan:
        _save(context, relative, text, plan, name)
        _built(context.root, plan, name, relative, box, left_out, warnings)
    size = plan['built'][name]['size']
    context.state.pop('product_empty', None)      # it holds the part now
    close(context, keep=False)
    if crew is not None:      # the lead puts it in the assembly
        crew.saved(name, size, beside or _gaps(plan, row))
        return result({'saved': relative, 'size_mm': size, 'next': f'{name} is saved and your work is done: the lead puts it in the assembly. Make no more calls. Reply in at most three sentences: what you left out, what you assumed about the parts beside yours, and any shared size that made it poor.'},
                      [source('model', relative)])
    _show(context, plan)
    placed, gaps, held = _seat(context, home, plan, row, draft)
    waiting = left(context.root, home)
    team = context.state.get('team')
    fits, mend = ({}, '') if waiting else fit(context, home, plan)
    context.state.setdefault('part_files', {})[relative] = name
    return result({'saved': relative, 'size_mm': size, **({'tell_the_person': unsettled} if unsettled else {}), 'in_the_assembly': placed, **({'held': held} if held else {}), **({'does_not_reach': gaps} if gaps else {}), **fits, 'left': waiting,
                   'next': ((f'Mend the gaps first: move its place in the plan, or open the part again with product_part(name="{name}"). ' if gaps else '')
                            + ((team.how(plan) if team is not None else '') or f'Next: product_part(name="{waiting[0]}").' if waiting else 'Every part is in. ' + mend + _outside(plan) + _moving(plan) + _story(plan) + 'assembly_repeat(kind="mirror") makes the other side of a part. assembly_state shows how each part is held. Then check with draft_measure '
                               'geometry.interference and look at it with view_look.'))},
                  [source('model', relative)])


def _large_kept(context: ToolContext, name: str, text: str, large: dict, reason: str) -> str:
    """A large clash the agent keeps with a reason: the person decides. The buckle of a watch went in with 169 mm3 of its strap inside it, because "fixes to" was reason
    enough (2027-01-02). -> what stays on the plan when nobody was there to say; raises when the person wants it mended."""
    said = ', '.join(f'{volume:.3g} mm3 inside {other} ({share:.0%} of the smaller part)' for other, (volume, share) in large.items())
    settled = context.state.setdefault('product_clash_agreed', {})
    key = (name, _hash(text), *sorted(large))
    if key in settled:
        return settled[key]
    ask, answer = _asker(context, again='Send the same product_finish again to wait for the answer.'), None
    if ask is not None:
        answer = ask([{'text': f'{name} stands {said}. The agent wants to leave it so: "{reason[:160]}". Is that right?', 'options': [MEND, KEEP]}])
    if answer is not None and KEEP.lower() not in answer.lower():
        raise ToolError(f'The person does not want {name} saved like this: {answer[:300]}', steer=True, hint=f'{name} stands {said}. Make room for one in the other, or move one, then product_finish() again.')
    settled[key] = '' if answer is not None else f'{name} stands {said}, and nobody has agreed to it yet.'
    return settled[key]


def _built(root, plan: dict, name: str, relative: str, box: list, left_out='', remarks=()) -> None:
    plan.setdefault('built', {})[name] = {'hash': _hash(_on_disk(root, relative)), 'box_mm': box, 'size': ' x '.join(f'{box[i + 3] - box[i]:.4g}' for i in range(3)) + ' mm',
                                          **({'left_out': str(left_out)[:300]} if str(left_out or '').strip() else {}),
                                          **({'remarks': [str(text)[:200] for text in remarks[:3]]} if remarks else {})}
    for kept in ('begun', 'aside'):
        (plan.get(kept) or {}).pop(name, None)


def _seat(context: ToolContext, home, plan: dict, row: dict, part) -> tuple[list[str], list[str], list[str]]:
    """A finished part put in the assembly at its places and held there. -> (the steps that place it, the joins it does not reach, what it is held on)"""
    _put_back(context, home, plan)
    placed = [] if row.get('form') else _place(context, home, plan, row, part)
    gaps = _gaps(plan, row)
    held = [] if gaps or row.get('form') else _hold(context, plan, row, placed)
    _show(context, plan)
    return placed, gaps, held


def _save(context: ToolContext, relative: str, text: str, plan: dict, name: str) -> None:
    from mtstudio.studio.studio_server import create_file
    from mtstudio.studio.studio_source_editing import save_source
    now, made = _on_disk(context.root, relative), (plan.get('built') or {}).get(name) or {}
    try:
        was = made.get('hash') or (context.state.get('product_empty') or ('', ''))[1]
        if now is None:
            create_file(Path(context.root), relative, text)
        elif _hash(now) == was:
            if now != text:
                save_source(Path(context.root), relative, text, was)
        else:
            raise ValueError('the file was made or changed by someone else meanwhile')
    except (ValueError, OSError) as error:
        raise ToolError(f'{name} was not saved: {error}', hint='Tell the person, or plan the part under another name.') from error
    from mtstudio.harness import file_tools
    made = file_tools.created(context)
    if now is None or relative in made or _hash(now) == (context.state.get('product_empty') or ('', ''))[1]:      # this agent made the file: a rejected proposal of the assembly takes it back (file_tools.made_by)
        made[relative] = text


def _place(context: ToolContext, home, plan: dict, row: dict, part) -> list[str]:
    """The part in the assembly, once at each of its places, its sizes following the assembly's. Already in: it stays as it is placed."""
    qualified = _class(context.root, _project(home), row['name'])
    there = [item['name'] for item in home.modules if item.get('class') == qualified]
    if there:
        return there
    has = {item['name'] for item in part.parameters} if part is not None else {item['name'] for item in context.get('library').resolve(qualified)[0].inputs}
    places = {place['name']: place for place in plan['places']}
    follow = {need: f'parameters.{need}' for need in row['needs'] if need in has and need in {item['name'] for item in home.parameters}}
    taken, base = {item['name'] for item in home.modules}, row['name'][0].lower() + row['name'][1:]
    for index, spot in enumerate(row['at'] or [''], 1):
        name = base if len(row['at']) < 2 else f'{base}_{index}'
        while name in taken:
            name += '_part'
        moved = {f'place{axis}': f'{spot}.{axis[1:]}' for axis in ('Dx', 'Dy', 'Dz')} if spot else {}
        moved = {key: value for (key, value), at in zip(moved.items(), places[spot]['at_mm']) if at or 'parameters.' in places[spot]['formulas']} if spot else {}
        try:
            home.apply('module.insert', {'class': qualified, 'name': name, 'bindings': {**follow, **moved}, 'expose': True})
        except ValueError as error:
            raise ToolError(f'{row["name"]} is saved, but it did not go into the assembly: {error}', hint=f'Put it in with draft_insert(class="{qualified}").') from error
        taken.add(name)
        there.append(name)
    return there


def _hold(context: ToolContext, plan: dict, row: dict, placed: list[str]) -> list[str]:
    """A finished part held on the part it is joined to, so it follows; and the parts already in that wait for this one, held on it.
    The way of a join counts: "Shade fixed to Arm" holds the Shade on the Arm. Held by whichever came first, the Shade (in before the Arm) stood
    on nothing and became a second base, and the Arm was then held on the Shade (floor lamp, 2026-12-19). A join that turns or slides is held
    fixed too, so every part reaches the base; its motion is given afterwards by changing that joint (_motion_text)."""
    from mtstudio.harness import tools
    home, project = context.state['draft'], _project(context.state['draft'])
    modules = {item['name']: str(item.get('class') or '') for item in home.modules}
    base = plan['parts'][0]['name'] if plan.get('parts') else ''

    def of(part: str) -> list[str]:
        return [name for name, kind in modules.items() if project_places.own_part(kind, project) == part]

    def held(name: str) -> bool:
        return any(other.startswith(f'{name}_on_') for other in modules)

    def hold(children: list[str], parents: list[str]) -> list[str]:
        out = []
        for index, name in enumerate(children):
            if held(name):
                continue
            parent = parents[index] if len(parents) == len(children) else parents[0]
            if tools.call('part.mate', context, {'part': name, 'to': parent})['ok']:
                out.append(f'{name} on {parent}')
                modules[f'{name}_on_{parent}'] = ''
        return out

    out = []
    for join in plan['joins']:
        child, parent = join['part'], join['to']
        if child == base:
            child, parent = parent, child      # the base stands on nothing: a join written from it ("Base holds Stem") is read the other way
        if child == row['name'] and (parents := of(parent)) and not out:
            out += hold(placed, parents)       # this part on its parent, once
        elif parent == row['name'] and (children := of(child)):
            out += hold(children, placed)      # the parts that waited for this one
    return out


def _moving(plan: dict) -> str:
    rows = [f'{join["part"]} {join["how"]} {join["to"]}' for join in plan['joins'] if MOVES.search(join['how'])]
    return (f'These still need their motion: {"; ".join(rows[:8])}. They stand in place already, so give each a joint there: draft_insert(class="Geometry.Joints.AsBuiltJoint") with solid (the part that moves), '
            'parent (what holds it), kind revolute or slider, and axis (a Geometry.Curves.TwoPointLine through its place). assembly_attach moves a part onto a face instead. ') if rows else ''


def _still(plan: dict, home) -> list[str]:
    """The joins that should move while neither of their two parts has a joint that moves."""
    project = _project(home)
    parts = {item['name']: part for item in home.modules if (part := project_places.own_part(item.get('class'), project))}
    free = set()
    for item in home.modules:
        kind, bindings = str(item.get('class') or ''), item.get('bindings') or {}
        if not kind.startswith('Geometry.Joints.') or kind.endswith(('.RigidJoint', '.MateFaces', '.Ground', '.GroundSolid')) or 'rigid' in str(bindings.get('kind') or ''):
            continue
        text = ' '.join(str(value) for value in bindings.values())
        free |= {part for name, part in parts.items() if re.search(rf'\b{re.escape(name)}\.', text)}
    return [f'{join["part"]} {join["how"]} {join["to"]}' for join in plan['joins'] if MOVES.search(join['how']) and not {join['part'], join['to']} & free]


def _motion_text(plan: dict, home) -> str:
    """Said once at the end: the lead of a pen read that three parts need their motion, looked the joint up and forgot it, and the clicker could not be clicked (2026-12-17)."""
    rows = _still(plan, home)
    held = [item['name'] for item in home.modules if str(item.get('class') or '') == 'Geometry.Joints.AsBuiltJoint' and 'rigid' in str((item.get('bindings') or {}).get('kind') or '')]
    return (f'In the plan these move, and in the model they stand fixed: {"; ".join(rows[:8])}. Give the part that moves a joint: an AsBuiltJoint with kind slider or revolute and an axis (a Geometry.Curves.TwoPointLine '
            f'through its place), with its stops{". The joints that hold parts now are " + ", ".join(held[:8]) + ": change the one of that part instead of adding a second" if held else ""}. '
            'One that is only put together that way and then stays, leave fixed and say so in your answer.') if rows else ''


def _boxes(plan: dict, row: dict) -> list[list[float]]:
    box = (plan.get('built') or {}).get(row['name'], {}).get('box_mm')
    if not box:
        return []
    places = {place['name']: place['at_mm'] for place in plan['places']}
    return [[box[i] + places[spot][i % 3] if spot else box[i] for i in range(6)] for spot in (row['at'] or [''])]


def _gaps(plan: dict, row: dict) -> list[str]:
    """The joins of this part whose other part is built and stands clear of it: their boxes do not even touch."""
    out, mine = [], _boxes(plan, row)
    for join in plan['joins']:
        if row['name'] not in (join['part'], join['to']):
            continue
        other = join['to'] if join['part'] == row['name'] else join['part']
        theirs = _boxes(plan, _row(plan, other))
        if not mine or not theirs:
            continue
        gap, axis = min(max((max(a[i] - b[i + 3], b[i] - a[i + 3]), 'xyz'[i]) for i in range(3)) for a in mine for b in theirs)
        if gap > GAP_MM:
            out.append(f'{row["name"]} {join["how"]} {other}, but they are {gap:.4g} mm apart along {axis}')
    return out


BESIDE_SECONDS = 20.0
SHARED_MM3 = 1.0      # less than this in common is two faces that touch; in small parts less than SHARED_PART of the smaller one (a pallet fork of 30 mm3 stood 0.65 mm3 in a wheel, 2027-01-02)
SHARED_PART = 0.002
LARGE_PART = 0.02       # more than this share of the smaller part inside the other is no fit: the person decides whether it stays, whatever the agent says of it
THREADED = re.compile(r'\b(thread|screw|bolt|weld)', re.I)      # a screw is drawn in its hole without the thread, a welded tube is drawn into the one it meets
BESIDE_FACES = 120    # two parts with more faces than this between them are left to the check at the end: Open CASCADE holds the whole Studio while it cuts curved skins


def _touch_mm3(a, b) -> float:
    """The most two parts may have in common and still only touch."""
    from mtstudio.harness.part_grade import _volume
    return max(0.01, min(SHARED_MM3, SHARED_PART * min(_volume(a), _volume(b)) * 1e9))


def _moved(shape, at_mm):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf, gp_Vec
    if not any(at_mm):
        return shape
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*(value / 1000 for value in at_mm)))
    return BRepBuilderAPI_Transform(shape, move, True).Shape()


def _spots(plan: dict, row: dict) -> list[list[float]]:
    places = {place['name']: place['at_mm'] for place in plan['places']}
    return [places[spot] if spot else [0.0, 0.0, 0.0] for spot in (row['at'] or [''])][:4]


def _beside(context: ToolContext, plan: dict, row: dict, solids: list) -> list[str]:
    """The open part against the parts that are built already, each where the plan puts it, on their real shapes: what runs into what, and which joined
    parts do not touch. Three agents drew a tape dispenser 191 s slower than one: the blade was turned into its holder and the axle head was longer than
    its counterbore, and nobody knew until every part was in (2026-12-18). A fault of the measuring says nothing."""
    try:
        from mtstudio.harness.part_grade import _volume
        from mtstudio.harness.part_tools import _draft_solids
        from mtstudio.kernel.geometry_contact import _gap, _shared_volume
        from mtstudio.kernel.geometry_kernel import _face_count
        home, out, end = _home(context), [], time.monotonic() + BESIDE_SECONDS
        large = context.state['product_large'] = {}
        own_faces = sum(_face_count(solid) for solid in solids)
        project, kept = _project(home), context.state.setdefault('product_beside', {})
        joined = {(join['to'] if join['part'] == row['name'] else join['part']): join['how'] for join in plan['joins'] if row['name'] in (join['part'], join['to'])}
        own_box = _boxes(plan, row)
        mine = [_moved(solid, at) for at in _spots(plan, row) for solid in solids]
        for other in plan['parts']:
            name, made = other['name'], (plan.get('built') or {}).get(other['name']) or {}
            if name == row['name'] or other.get('form') or not made.get('hash') or time.monotonic() > end:
                continue
            near = any(all(a[i] - 1 <= b[i + 3] and b[i] - 1 <= a[i + 3] for i in range(3)) for a in own_box for b in _boxes(plan, other))
            if not near and name not in joined:
                continue
            if kept.get(name, ('',))[0] != made['hash']:
                own = ToolContext(context.root, project=context.project, allow=tuple(context.allow))
                own.state['draft'], own.stop = Draft(context.root, _path(context.root, project, name)), context.stop
                kept[name] = (made['hash'], [_moved(solid, at) for at in _spots(plan, other) for solid in _draft_solids(own)])
            theirs = kept[name][1]
            if own_faces + sum(_face_count(solid) for solid in theirs) > BESIDE_FACES:
                continue
            shared = [(volume * 1e9, centre) for a in mine for b in theirs for volume, centre in [_shared_volume(a, b)] if volume and volume * 1e9 > _touch_mm3(a, b)] if near else []
            here = _spots(plan, row)[0]
            reach = '; '.join(', '.join(f'{axis} {box[k] - here[k]:.4g} to {box[k + 3] - here[k]:.4g}' for k, axis in enumerate('xyz')) for box in _boxes(plan, other)[:2])
            seen = f' Seen from the origin of {row["name"]}, {name} reaches {reach} mm' if reach else ''      # so nobody has to open the other part to find it: one agent spent ten minutes on that (2026-12-19)
            if shared:
                volume, centre = max(shared, key=lambda item: item[0])
                share = volume / max(min(sum(_volume(solid) for solid in bodies) * 1e9 / max(1, len(_spots(plan, owner))) for bodies, owner in ((mine, row), (theirs, other))), 1e-9)
                if share > LARGE_PART and volume > 0.1 and not THREADED.search(joined.get(name, '')):
                    large[name] = (volume, share)
                out.append(f'{row["name"]} and {name} run into each other: they share {sum(item[0] for item in shared):.3g} mm3, most of it round '
                           f'{", ".join(f"{axis} {value * 1000 - at:.4g}" for axis, value, at in zip("xyz", centre, here))} mm from the origin of {row["name"]}.{seen}')
            elif name in joined:
                gaps = [gap * 1000 for a in mine for b in theirs if (gap := _gap(a, b)) is not None]
                if gaps and min(gaps) > PLAY_MM[bool(MOVES.search(joined[name]))]:
                    out.append(f'{row["name"]} {joined[name]} {name}, but {min(gaps):.3g} mm lies between them at the nearest.{seen}')
        return out
    except Exception:   # noqa: BLE001
        return []


def _apart(context: ToolContext, home, plan: dict) -> tuple[list[str], list[str]]:
    """The joined parts as they stand in the assembly, measured on their real shapes. The spring of a pen stood inside the barrel and touched nothing, and the boxes
    round the two did meet (2026-12-17). -> (the joins whose parts stand clear of each other, the joins there was no time for)"""
    from mtstudio.harness.part_overlaps import _step
    from mtstudio.kernel.geometry_contact import _gap
    kept = context.state.get('evaluation')
    if not kept or kept[0] != home.revision:
        kept = context.state['evaluation'] = (home.revision, home.context())
    project, shapes, found, unseen, end = _project(home), {}, [], [], time.monotonic() + FIT_SECONDS
    steps = {item['name']: project_places.own_part(item.get('class'), project) or str(item.get('class') or '') for item in home.modules}
    for mesh, shape in kept[1].parts()[0]:
        shapes.setdefault(steps.get(_step(mesh)), {}).setdefault(_step(mesh), []).append(shape)
    for join in plan['joins']:
        one, two = shapes.get(join['part']), shapes.get(join['to'])
        if not one or not two:
            continue
        worst, said = 0.0, f'{join["part"]} {join["how"]} {join["to"]}'
        many, few = (one, two) if len(one) >= len(two) else (two, one)      # each of the four wheels has to meet its leg
        for bodies in list(many.values())[:4]:
            if time.monotonic() > end:
                unseen.append(said)
                break
            gaps = [gap for mine in bodies for others in few.values() for other in others if (gap := _gap(mine, other)) is not None]
            worst = max(worst, min(gaps, default=0.0) * 1000)
        if worst > PLAY_MM[bool(MOVES.search(join['how']))]:
            found.append(f'{said}: {worst:.2g} mm between them at the nearest')
    return found, unseen


def fit(context: ToolContext, home, plan: dict) -> tuple[dict, str]:
    """What the gaps between joined parts say, for the answer and for what to do next."""
    try:
        found, unseen = _apart(context, home, plan)
    except Exception as error:   # noqa: BLE001  (a measurement that fails must not cost the report, and must not pass for a good one)
        return {'gaps_not_measured': f'{type(error).__name__}: {error}'[:200]}, ''
    return ({**({'do_not_touch': found} if found else {}), **({'gaps_not_measured': unseen} if unseen else {})},
            'do_not_touch names joined parts that stand clear of each other. A little play in a fit is meant; a part that should rest on, press into or be held by another and does not is floating: '
            'give it its seat, shoulder or the right place. ' if found else '')


def _story(plan: dict) -> str:
    return f'Go through how it is used, part by part, and see that the model can do it: {plan["use"]} ' if plan.get('use') else ''


def _outside(plan: dict) -> str:
    """Every part is in: how far the product reaches past the outer shape agreed for it, and which parts do it (a mouse asked for at 128 mm came out 136 mm long and
    nothing said so, 2026-12-17). By boxes, so a wheel that should stand proud is named too: the agent decides."""
    forms = [box for row in plan['parts'] if row.get('form') for box in _boxes(plan, row)]
    if not forms:
        return ''
    whole, found = [min(box[i] for box in forms) for i in range(3)] + [max(box[i + 3] for box in forms) for i in range(3)], []
    for row in plan['parts']:
        over = [(max(whole[i] - box[i], box[i + 3] - whole[i + 3]), 'xyz'[i]) for box in _boxes(plan, row) for i in range(3)] if not row.get('form') else []
        if over and max(over)[0] > GAP_MM:
            found.append(f'{row["name"]} {max(over)[0]:.3g} mm along {max(over)[1]}')
    return f'These reach outside the outer shape: {"; ".join(found[:8])}. Mend each one that should not. ' if found else ''


def _drop_empty(context: ToolContext) -> None:
    """Take back the empty file a part was opened with, unless something was saved in it."""
    relative, text_hash = context.state.pop('product_empty', None) or ('', '')
    now = _on_disk(context.root, relative) if relative else None
    if now is not None and _hash(now) == text_hash:
        (Path(context.root) / relative).unlink()


def close(context: ToolContext, keep: bool = True):
    """Back to the assembly. A part that was open and not finished is kept with the plan, not as a file: opening it again goes on with it.
    -> the assembly's draft, or None when no part was open."""
    home, name, part = context.state.pop('product_home', None), context.state.pop('product_part', None), context.state.get('draft')
    if home is not None:
        _drop_empty(context)
        if part is not None and part is not home:
            (context.state.get('drafts') or {}).pop(part.source_path, None)      # it is saved by product_finish, not handed in as a file of its own (studio_submit)
        plan = load(context.root, home.source_path)
        if keep and plan and part is not None and len(part.script) > getattr(part, 'start', 0):
            with changing(context.root, home.source_path) as plan:
                plan.setdefault('begun', {})[name] = part.source
        context.state['draft'] = home
        context.state.pop('evaluation', None)
        context.forget('library')      # the classes were read before this part was one
        shown = context.state.get('product_shown')
        if keep and plan and shown is not None:
            shown(view(context.root, home, plan))
    return home


def _state(context: ToolContext):
    if context.state.get('product_pending'):
        return _make(context, **context.state['product_pending'])      # the plan stands before the person: wait for what they say
    home = _home(context)
    plan = load(context.root, home.source_path)
    if plan is None:
        return result({'plan': None, 'next': 'No plan for this assembly yet: product_plan makes one.'}, [source('model', home.source_path)])
    if not open_part(context):
        _put_back(context, home, plan)
    team = context.state.get('team')
    shown = view(context.root, home, plan, team.working() if team is not None and team.busy() else open_part(context))
    waiting = [row['name'] for row in shown['parts'] if row['state'] != 'done']
    return result({**shown, 'left': waiting, 'next': f'product_finish() for {open_part(context)}.' if open_part(context) else how if team is not None and waiting and plan.get('approved') and (how := team.how(plan)) else f'product_part(name="{waiting[0]}").' if waiting and plan.get('approved')
                   else 'Every part is in the assembly.' if plan.get('approved') else 'Not agreed yet: send it again with product_plan.'}, [source('model', home.source_path)])


def opening_line(root, draft) -> str:
    """One line for a run's first message when the open assembly has a plan with parts left: the build goes on, it does not start over."""
    waiting = left(root, draft) if draft is not None and getattr(draft, 'kind', 'model') == 'model' else []
    return (f'\n\nThis assembly has an agreed product plan, with {len(waiting)} part{"" if len(waiting) == 1 else "s"} not built yet ({", ".join(waiting[:12])}). When the person asks to go on, '
            'go on from it: product_state shows it. Do not plan again.') if waiting else ''


def round_text(context: ToolContext) -> str:
    """When the agent says it is done: what the agreed plan still lacks, or ''."""
    if open_part(context):
        return f'The part {open_part(context)} is still open and not saved. Finish it now: complete it and call product_finish().'
    draft = context.state.get('draft')
    waiting = left(context.root, draft) if draft is not None and getattr(draft, 'kind', 'model') == 'model' else []
    team = context.state.get('team')
    how = waiting and team is not None and team.how(load(context.root, draft.source_path)) or ''
    return (f'The plan the person agreed to has {len(waiting)} part{"" if len(waiting) == 1 else "s"} left: {", ".join(waiting)}. {how or f"Go on with product_part(name={chr(34)}{waiting[0]}{chr(34)})."} '
            'If one cannot be built with these tools, say so in your summary and go on with the next.') if waiting else _motion_once(context, draft) or compare_once(context, draft)


def compare_once(context: ToolContext, draft) -> str:
    """Once, when every part of the agreed plan is in: put the picture beside real products. The watch of 2027-01-02 passed every check and looked like a school project; eight
    things that made it a watch were found this way, and by no check."""
    if draft is None or getattr(draft, 'kind', 'model') != 'model' or not context.state.get('product_used') or context.state.get('compared_told') == draft.source_path:
        return ''
    plan = load(context.root, draft.source_path)
    if not plan or not plan.get('approved') or left(context.root, draft):
        return ''
    context.state['compared_told'] = draft.source_path
    what = str(plan.get('product') or 'product')[:80]
    return (f'Every part is in. Before you hand it in, put it beside the real thing. 1. view_look from iso, from the side people see first, and close up on a joint. 2. Look at photos of two real ones: '
            f'web_search(query="{what} product photo") and web_open with look=true, or pictures the person gave. No web here: go by what you know of real ones, and say that you did. '
            '3. Write down every difference that shows, by this list: the outline from above and from the side; edges that catch light; joints, seals and screws left open to view; parts that are one flat '
            'plate; proportions, and parts that stop short; gaps of uneven width; one colour and finish all over; what is printed, sewn or engraved. 4. Mend what you can (skill_read shape-recipes has '
            'the shapes, product_part opens a part again) and name the rest in your summary. Copy no maker\'s name, logo or protected design.')


def _motion_once(context: ToolContext, draft) -> str:
    if draft is None or getattr(draft, 'kind', 'model') != 'model' or context.state.get('motion_told'):
        return ''
    plan = load(context.root, draft.source_path)
    text = _motion_text(plan, draft) if plan and plan.get('approved') else ''
    context.state['motion_told'] = bool(text)
    return text


def register_tools() -> None:
    register(Tool('product.plan', 'Plan a product of many parts', 'Before anything is drawn: the parts of a product, the sizes they share, where each stands and what joins what. It is checked (every part joined to '
                  'another, every size and place known, sums that must agree) and shown to the person, who agrees or says what to change. Then the sizes and places are in the open assembly and the parts are built one '
                  'at a time. Send the whole plan each time. Read the skill design-architecture first.',
                  (Param('product', 'string', 'What it is, in a few words'),
                   Param('parts', 'value', 'The different parts, the base first, each on one line: ["MainStrut: carries the load from the wheel to the frame | has: outer cylinder, two lugs with bores, gland nut | '
                         'needs: strut_d, strut_len | at: strut_top | made: machined | group: Leg"], or as objects with name and these keys. has: what a maker would have to make. made: how it is made, as the real one is: sheet, weldment, moulded, cast, printed, machined, turned or bought (a motor, a heating element, a bearing: drawn as its outside only); screws, nuts and washers are no parts of the plan, assembly_fasten puts them in at the end. needs: names from sizes, and another part only when this one cannot be drawn before that one is there (it then waits for it). at: names from places, one for each copy; leave it out '
                         'for a part drawn in the product\'s own coordinates. A curved product (a mouse, a kettle, a car body): list its outer shape first as a form, "Outside: the whole outer shape | has: ... | needs: body_l | form", '
                         'and name it in needs of each shell, cover and button that is cut from it.'),
                   Param('sizes', 'array', 'The sizes more than one part uses, each with its unit, later ones from earlier ones: ["track = 2600 mm", "half = track / 2"]'),
                   Param('places', 'array', 'The skeleton: named points the parts stand on, name: x, y, z, from the sizes: ["axle_left: 0, half, tyre_d / 2", "sensor: length - 15 mm, 0, 8 mm"]. A number without a unit is mm.', False, default=[]),
                   Param('joins', 'array', 'What joins what: ["Wheel turns on Axle", "Axle pressed into Piston"]. Every part reaches the base through these.'),
                   Param('checks', 'array', 'Only when the request gives one thing twice: a sum of names from sizes on each side, no words in it: ["wing sweep: atan(tip_back / half_span) = 45 deg"]. Leave it out otherwise.', False, default=[]),
                   Param('motion', 'array', 'For a product with gears: what has to turn how, a part and the part that drives it: ["HourHand = MinuteHand / 12", "Screw = -Motor / 20"] (a minus sign: the other way). Give the teeth in joins, "Pinion (12) meshes with Wheel (36)"; the ratio and the direction are checked before anything is drawn. calc_gear_train works the teeth out.', False, default=[]),
                   Param('questions', 'value', 'Only where the request contradicts itself or a size that shapes the product is missing: "Sweep 45 or 51 degrees? | 45 deg | 51 deg". At most 3.', False, default=[]),
                   Param('use', 'string', 'In two or three sentences: how a person uses the product from picking it up to putting it away, and which part does each thing. A part this story does not need is left out '
                         'of the plan, unless the request asks for it (a click pen hides its own point, so it has no cap); one it needs and nobody listed is added.', False, default=''),
                   Param('assumed', 'array', 'What you decided yourself, one line each', False, default=[])),
                  lambda context, **given: _make(context, **given), access='screen', returns='{agreed, build_order, first, answers, next}'))
    register(Tool('product.part', 'Open a part of the plan', 'Open one part of the agreed plan in a file of its own. From then on the part and draft tools work on that file, until product_finish. Its shared sizes are there as parameters.',
                  (Param('name', 'string', 'The part, as in the plan'), Param('aside', 'string', 'Only when a part is open that you cannot get right: why. It is kept as it is for later, and this one is opened', False, default='')), _part, access='screen', returns='{part, file, must_have, sizes, stands_at, joins, next}', example='product_part(name="MainStrut")'))
    register(Tool('product.finish', 'Finish the open part', 'Check the open part by itself (it builds, it is one solid, it has what the plan lists), save its file in the project\'s library and put it in the assembly at its places. '
                  'Then the assembly is open again.',
                  (Param('left_out', 'string', 'What the plan lists and you left out, or a fault you keep, and why', False, default=''), Param('pieces', 'integer', 'How many loose solids it is made of, grouped with part_component first (default 1: a part is one solid)', False, default=1)),
                  _finish, access='screen', returns='{saved, size_mm, in_the_assembly, does_not_reach, left, next}', example='product_finish()'))
    register(Tool('product.state', 'How far the product is', 'The agreed plan, each part with where it stands (to build, built, done), and what is next.', (), _state, access='screen', returns='{parts, sizes, places, joins, left, next}'))


register_tools()
