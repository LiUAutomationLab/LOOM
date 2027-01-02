"""One-step tools for putting an assembly together: what the app's buttons do with parts, for an agent.

A run on a LEGO chair (2026-12-14) listed what an agent could not do in an assembly though a person could: move a part onto a face, repeat a part,
see how the parts are held, explode the view, group parts in a sub-assembly, put screws in holes, and give one part its material. Each tool here
is one command of the buttons (studio_commands), or a class inserted as its panel does, so a person reviews the same step they would have made.

All but `assembly.state` are `propose` tools on the open draft, like the part tools; nothing is saved until a person applies it.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.harness import draft_tools, units
from mtstudio.harness.draft_tools import _draft
from mtstudio.harness.part_tools import _added, _bodies, _class, _count, _free, _insert, _module, _modules, _shown
from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source

# the commands these tools run besides module.mate and module.edit
COMMANDS = {'component.place', 'component.fix', 'component.pattern', 'component.mirror', 'component.dissolve',
            'explode.auto', 'explode.save', 'explode.delete'}
JOINTS = ('fix', 'hinge', 'slide', 'mate')
HOW = ('on', 'in', 'flush with', 'tangent to', 'parallel to', 'square to')
KINDS = ('row', 'circular', 'curve', 'holes', 'mirror')
ROUND = ('round', 'wall')
NUMBER = re.compile(r'\s*([-+]?(?:\d+\.?\d*|\.\d+))\s*([A-Za-z]*)\s*')


# ---------------------------------------------------------------- helpers
def _record(context) -> dict:
    from mtstudio.harness.assembly_evaluators import mate_record
    return mate_record(context.root, _draft(context).source)


def _parts(context) -> list[str]:
    """The parts of the assembly by name; the bodies of the draft when nothing in it is a part yet."""
    return [row['name'] for row in _record(context)['components']] or _bodies(context)


def _part(context, name) -> str:
    """The module a part is, from its name, `lid.solid` or `lid.bottom`; refused with the parts there are."""
    text = str(name or '').strip().split('.')[0]
    if not text or _module(context, text) is None:
        raise ToolError(f'There is no part {name!r}.', hint='Parts: ' + (', '.join(_parts(context)) or 'none yet') + '.')
    return text


def _names(value) -> list[str]:
    rows = value if isinstance(value, (list, tuple)) else re.split(r'[,\s]+', str(value or '').strip('[] '))
    return list(dict.fromkeys(str(row).strip(' "\'') for row in rows if str(row).strip(' "\'')))


def _said(value) -> bool:
    return value is not None and bool(str(value).strip())


def _number(value, unit: str, what: str) -> float:
    """A length in mm or an angle in deg from "12 mm", "1 in" or a bare number, which is in that unit already."""
    if not _said(value):
        return 0.0
    found = NUMBER.fullmatch(str(value))
    if not found:
        raise ToolError(f'{what} is a number with a unit, such as 12 {unit}, not {value!r}.',
                        hint='To follow a parameter, make it with a number first, then bind that input of what was made with draft_set_input (value "inputs.pitch").')
    if not found[2] or found[2] == unit:
        return float(found[1])
    try:
        return round(units.convert(float(found[1]), found[2], unit), 9)
    except (ValueError, KeyError) as error:
        raise ToolError(f'{what}: {found[2]} is not a unit for it.', hint=f'Write it in {unit}.') from error


def _with_unit(value, unit: str) -> str:
    text = str(value if value is not None else '').strip()
    found = NUMBER.fullmatch(text)
    return f'{text} {unit}' if found and not found[2] else text


def _standing(context, name: str) -> list[str]:
    """Every solid of a part where its mates and its place leave it."""
    from mtstudio.studio.studio_commands import standing_body
    try:
        port, kind = standing_body(context.root, _draft(context).source, name)
    except ValueError as error:
        raise ToolError(str(error), hint='Parts: ' + ', '.join(_parts(context)) + '.') from error
    if kind == 'Solid':
        return [port]
    module, _, output = port.partition('.')
    return [f'{port}[{index}]' for index in range(_count(context, module, output))]


def _built(context) -> list[str]:
    """What the build of the draft says is wrong (a face no part has, a mate undone); the build is kept for draft_measure."""
    draft = _draft(context)
    kept = context.state.get('evaluation')
    if not kept or kept[0] != draft.revision:
        kept = context.state['evaluation'] = (draft.revision, draft.context())
    try:
        return [str(text) for text in kept[1].built()[1]]
    except Exception as error:   # noqa: BLE001  (the answer says it, the step stays for the agent to mend or undo)
        return [str(error)]


def _answer(context, made: str, extra: dict) -> dict:
    """What was made, how each part is held now, and what the build finds wrong with it."""
    found, wrong = _record(context), _built(context)
    data = {'made': made, **extra, 'parts': {row['name']: row['state'] for row in found['components']}}
    if wrong:
        data['build_says'] = wrong[:6]
        data['next'] = 'Mend what the build says, or take the step back with draft_undo.'
    return result(data, [source('model', _draft(context).source_path)])


def _run(context, command: str, params: dict) -> str:
    """Run an app command on the draft; its own words for what it did."""
    draft = _draft(context)
    draft_tools._apply(context, command, params)
    return draft.script[-1]['summary']


def _names_now(context) -> set:
    return {row['name'] for row in _modules(context)}


# ---------------------------------------------------------------- the tools
def _state(context):
    """The assembly as the app reads it: each part and how it is held, each mate and the motion it leaves, and what to change."""
    from mtstudio.studio.assembly_mates import build_findings, built_record, findings
    from mtstudio.studio.exploded_views import views_of
    draft, found = _draft(context), _record(context)
    found = built_record(context.root, draft.source_path, draft.source, found)
    parts = []
    for row in found['components']:
        file = str(getattr(context.get('library').resolve(row['class'])[0], 'source_path', '') or '').replace('\\', '/')
        on = sorted({mate['parent'] for mate in found['mates'] if row['name'] in mate['parts'] and mate['parent']})
        parts.append({'name': row['name'], 'class': row['class'], 'held': row['state'], **({'on': on} if on else {}), **({'file': file} if file.startswith('User Library/') else {}),
                      **({'copies': row['count']} if row['count'] != 1 else {}), **({'placed_at': row['transform']} if row['transform'] else {})})
    mates = [{'name': row['name'], 'part': row['part'], 'onto': row['parent'], 'joint': row['class'].rsplit('.', 1)[-1], 'leaves': row['leaves'] or 'nothing'}
             for row in found['mates']]
    views = [view['name'] for view in views_of(draft.source)]
    data = {'parts': parts, 'mates': mates, 'base': found['base'],
            'to_change': [row['detail'] for row in findings(found) + build_findings(context.root, draft.source_path, draft.source)],
            'parts_list': [{'part': row['part'], 'count': row['count'], **({'number': row['number']} if row.get('number') else {})} for row in found['parts_list']], **({'exploded_views': views} if views else {})}
    if any('file' in row for row in parts):
        data['note'] = 'A part with a file is changed there: file_switch(source_path=its file) opens it as the draft, and file_switch comes back here.'
    if not parts:
        data['note'] = 'Nothing here is a part of an assembly yet: insert part files with draft_insert, or group bodies with part_component.'
    return result(data, [source('model', draft.source_path)])


def _attach(context, part, to, joint='fix', how='', turn='', by='', start='', stop='', along='', flipped=False):
    joint, how = str(joint or 'fix').strip().lower(), str(how or '').strip().lower()
    faces = []
    for text in (part, to):
        text = ' '.join(str(text or '').split())
        name = _part(context, text)
        if '.' not in text:
            raise ToolError(f'Say which face of {name}: {name}.top, .bottom, .front, .back, .left, .right, .round (the outside of a shaft) or .wall (the inside of a hole).',
                            hint='assembly_attach(part="lid.bottom", to="box.top"). To hold a part where it is drawn, with no face, use part_mate.')
        # a number with no unit is in mm here, as everywhere in these tools; in the file it would be metres, and the part 600 m away (2026-12-17)
        text = re.sub(r'\bnear\s*\(([^()]*)\)', lambda found: f'near ({", ".join(_with_unit(one, "mm") for one in found[1].split(","))})', text)
        faces.append((name, text))
    if faces[0][0] == faces[1][0]:
        raise ToolError('A part is attached to another part, not to itself.')
    from mtstudio.harness.part_tools import _solid_ports
    try:
        many = len(_solid_ports(context, faces[0][0]))
    except ToolError:
        many = 1
    if many > 1 and joint == 'fix' and ' near' not in faces[0][1]:
        # one body's face of a group: the fix put that face's middle on the other face and moved the whole group with it; the agent undid it
        # three times (tic-tac-toe, 2026-12-22)
        raise ToolError(f'{faces[0][0]} is {many} bodies, so {faces[0][1]} is the face of one of them, and fixing it would move the whole group to put '
                        f'that face on {faces[1][1]}. Nothing was changed.',
                        hint=f'Drawn where it belongs: part_mate(part="{faces[0][0]}", to="{faces[1][0]}") holds it there. To move it: '
                             f'assembly_attach(part="{faces[0][0]}.bottom near (x, y, z)", to="{faces[1][1]} near (x, y, z)"), the same point on both keeps it in place.')
    earlier = [row['name'] for row in _record(context)['mates'] if row.get('part') == faces[0][0] and str(row.get('class', '')).rsplit('.', 1)[-1] in ('AsBuiltJoint', 'MateSolids')]   # a hold where drawn
    sides = [text.split(' near')[0].rsplit('.', 1)[-1] for _, text in faces]
    how = how or ('in' if all(side in ROUND for side in sides) else 'on')
    words = [joint, faces[0][1], how, faces[1][1]]
    if _said(along):
        words += ['along', str(along).strip()]
    stops = 'deg' if joint == 'hinge' else 'mm'
    for word, value, unit in (('turn', turn, 'deg'), ('by', by, 'mm'), ('from', start, stops), ('to', stop, stops)):
        if _said(value):
            words += [word, _with_unit(value, unit)]
    if flipped:
        words.append('flipped')
    line = ' '.join(words) + ';'
    for name in earlier:      # one placement per part: part_component(on=...) held it already, and the second mate fought the first (tic-tac-toe, 2026-12-22)
        _run(context, 'module.delete', {'name': name})
    before = _names_now(context)
    _run(context, 'module.mate', {'line': line})
    made = _added(context, before)
    leaves = next((row['leaves'] for row in _record(context)['mates'] if row['name'] == made), '')
    slid = {'stands': f'The middles of the two faces are together now, so {faces[0][0]} may have moved along the slide. by="-100 mm" or by="100 mm" puts it somewhere else on it; '
                      'the stops are counted from the middles too.'} if joint == 'slide' and not _said(by) else {}
    return _answer(context, made, {'line': line, 'leaves': leaves or 'nothing', **slid, **({'replaced': f'{", ".join(earlier)}, which held {faces[0][0]} before'} if earlier else {}),
                                   'check': 'draft_measure(evaluator="geometry.interference"): a part on the wrong side overlaps; flipped=true turns it over.'})


def _place(context, part, dx='', dy='', dz='', angle='', fixed=None):
    name = _part(context, part)
    moved = {key: _with_unit(value, 'deg' if key == 'angle' else 'mm') for key, value in (('dx', dx), ('dy', dy), ('dz', dz), ('angle', angle)) if _said(value)}
    if not moved and not _said(fixed):
        raise ToolError('Say where the part goes: dx, dy, dz (mm), angle (deg) or fixed.', hint='assembly_place(part="frame", dx="100 mm", fixed=true)')
    did = []
    if moved:
        did.append(_run(context, 'component.place', {'name': name, **moved}))
    if _said(fixed):
        did.append(_run(context, 'component.fix', {'name': name, 'fixed': str(fixed).strip().lower() not in ('false', 'no', '0')}))
    held = next((row['state'] for row in _record(context)['components'] if row['name'] == name), '')
    note = {'note': f'{name} stands at coordinates, so it does not follow the part it touches: assembly_attach mates it onto a face.'} if moved and held not in ('fixed', 'mated') else {}
    return _answer(context, name, {'did': '. '.join(did), **note})


def _repeat(context, part, kind='row', count=0, dx='', dy='', dz='', angle='', cx='', cy='', path='', spacing='', hole_on='', hole_at='',
            plane='YZ', offset='', hand='', separate=False, count2=0, dx2='', dy2='', dz2='', colours=''):
    colours = _names(colours)
    separate = separate or bool(colours)      # each with its own colour: parts of their own
    name, kind, before = _part(context, part), str(kind or 'row').strip().lower(), _names_now(context)
    if kind == 'mirror':
        did = _run(context, 'component.mirror', {'name': name, 'plane': str(plane or 'YZ').upper(), 'offset': _number(offset, 'mm', 'offset'), **({'hand': hand} if hand else {})})
        return _answer(context, _added(context, before), {'did': did})
    params = {'name': name, 'kind': kind}
    if kind != 'holes':
        if int(count or 0) < 2:
            raise ToolError('count is how many there are in all, the first one included: 2 or more.', hint='assembly_repeat(part="wheel", kind="row", count=4, dx="80 mm")')
        params['count'] = int(count)
    if kind == 'row':
        params.update(dx=_number(dx, 'mm', 'dx'), dy=_number(dy, 'mm', 'dy'), dz=_number(dz, 'mm', 'dz'))
    elif kind == 'circular':
        params.update(cx=_number(cx, 'mm', 'cx'), cy=_number(cy, 'mm', 'cy'), **({'angle': _number(angle, 'deg', 'angle')} if _said(angle) else {}))
    elif kind == 'curve':
        params.update(path=str(path or '').strip(), spacing=_number(spacing, 'mm', 'spacing'))
    elif kind == 'holes':
        if not hole_on or not hole_at:
            raise ToolError('Copies in every hole need the hole the part stands in: hole_on (the part with the holes) and hole_at (a Pick on that hole).',
                            hint='view_select(kind="faces") gives the Pick(...) of the wall of the hole.')
        params.update(holeBody=_part(context, hole_on), holeAt=str(hole_at).strip())
    if int(count2 or 0) > 1 and (kind != 'row' or not separate):
        raise ToolError('A grid (count2) is a row of separate parts.', hint='assembly_repeat(part="brick", count=4, dx="32 mm", count2=3, dy2="16 mm", separate=true). Or repeat the first row again with a second call.')
    if separate:
        params['linked'] = False
    did = _run(context, 'component.pattern', params)
    made = [row['name'] for row in _modules(context) if row['name'] not in before]
    if int(count2 or 0) > 1:
        step = dict(dx=_number(dx2, 'mm', 'dx2'), dy=_number(dy2, 'mm', 'dy2'), dz=_number(dz2, 'mm', 'dz2'))
        for one in [name, *made]:
            _run(context, 'component.pattern', {'name': one, 'kind': 'row', 'count': int(count2), 'linked': False, **step})
        made = [row['name'] for row in _modules(context) if row['name'] not in before]
        did = f'{did}. {int(count)} x {int(count2)} in a grid'
    if colours:
        for at, one in enumerate([name, *made]):
            _look(context, one, {'colour': colours[at % len(colours)]})
        made = [row['name'] for row in _modules(context) if row['name'] not in before]
    note = 'Each copy is a part of its own: give each its colour, material or sizes.' if separate else \
        f'The copies follow {name}: its mates, its place and its sizes. separate=true makes parts of their own instead, each with its own colour.'
    return _answer(context, made[-1] if made else '', {'did': did, 'all_made': made, 'note': note})


def _explode(context, name='', distance='', steps=None, remove=False):
    from mtstudio.studio.exploded_views import views_of
    name, draft = ' '.join(str(name or '').split()), _draft(context)
    if remove:
        did = _run(context, 'explode.delete', {'name': name})
    elif steps:
        rows = []
        for number, row in enumerate(steps if isinstance(steps, list) else [steps], 1):
            if not isinstance(row, dict) or not row.get('parts'):
                raise ToolError(f'Step {number} is {{parts, move}}.', hint='steps=[{"parts": ["lid"], "move": [0, 0, 40]}] (mm); turn (deg) and axis are optional.')
            move = row.get('move') or [0, 0, 0]
            if not isinstance(move, (list, tuple)) or len(move) != 3:
                raise ToolError(f'Step {number}: move is three lengths in mm, such as [0, 0, 40].')
            rows.append({**{key: row[key] for key in ('axis', 'trail') if key in row}, 'parts': [_part(context, part) for part in _names(row['parts'])],
                         'move': [_number(value, 'mm', 'move') for value in move], **({'turn': _number(row['turn'], 'deg', 'turn')} if row.get('turn') else {})})
        name = name or 'Exploded'
        there = any(view['name'] == name for view in views_of(draft.source))
        did = _run(context, 'explode.save', {'view': {'name': name, 'steps': rows}, **({'was': name} if there else {})})
    else:
        did = _run(context, 'explode.auto', {**({'distance': _number(distance, 'mm', 'distance')} if _said(distance) else {}), **({'name': name} if name else {})})
    return result({'did': did, 'exploded_views': views_of(draft.source), 'note': 'Only the 3D view shows it; the model, its checks and its exports stay together.'},
                  [source('model', draft.source_path)])


def _group(context, parts, name):
    from mtstudio.harness.file_tools import _name, created
    from mtstudio.harness.outside_agent import project_of
    from mtstudio.studio.project_places import part_file
    draft, names = _draft(context), [_part(context, part) for part in _names(parts)]
    if len(names) < 2:
        raise ToolError('A sub-assembly holds two parts or more.', hint='assembly_group(parts=["axle", "wheel"], name="WheelSet")')
    name = _name(name)
    relative = part_file(context.root, project_of(draft.source_path), name, 'assembly')
    file = Path(context.root) / relative
    if file.is_file() and relative not in created(context):      # one this run made and took back is written again only with the same text
        raise ToolError(f'There is a {name} in this project already.', hint='Choose another name: nothing was made.')
    before = _names_now(context)
    try:
        step = draft.apply('component.make_subassembly', {'class_name': name, 'names': names})
    except ValueError as error:
        raise ToolError(str(error), hint='Nothing was changed. assembly_state shows which parts are mated together.') from error
    if file.is_file():      # the file goes with the proposal, as file_extract_part's does
        created(context)[relative] = file.read_text(encoding='utf-8').replace('\r\n', '\n')
    return _answer(context, _added(context, before), {'did': step['summary'], 'created': relative})


def _ungroup(context, part):
    name, before = _part(context, part), _names_now(context)
    did = _run(context, 'component.dissolve', {'name': name})
    return _answer(context, '', {'did': did, 'all_made': [row['name'] for row in _modules(context) if row['name'] not in before]})


def _fasten(context, parts, hole_at='', hole_on='', every=True, size='auto', head='auto', washers='auto', nut='auto', grade='', name=''):
    names = [_part(context, part) for part in _names(parts)]
    if len(names) < 2:
        raise ToolError('Name the parts the screw goes through, the one under its head first.', hint='assembly_fasten(parts=["cover", "box"])')
    bindings = {'joined': [solid for part in names for solid in _standing(context, part)]}
    if _said(hole_at):
        at = str(hole_at).strip()
        bindings.update(holeSolid=_standing(context, _part(context, hole_on or names[0]))[0], holeAt=at if at.startswith('[') else f'[{at}]')
    if not every:
        bindings['every'] = 'false'
    chosen = (('size', size), ('head', head), ('washers', washers), ('nut', nut), ('grade', grade))
    bindings.update({key: str(value).strip() for key, value in chosen if _said(value) and str(value).strip() != 'auto'})
    before = _names_now(context)
    _insert(context, 'Geometry.Hardware.FastenersInHoles', bindings, _free(context, name or 'screws'), None)
    made, extra = _shown(context, _added(context, before)), {'through': names}
    if not _built(context):
        try:
            extra.update(pieces=_count(context, made, 'parts'), note='Screws, washers and nuts counted together. Check them with draft_measure(evaluator="fasteners.fit").')
        except ToolError:
            pass
    return _answer(context, made, extra)


def _look(context, name, given: dict) -> tuple[str, str]:
    """Set a material, colour or finish on a part: on its own inputs, or with a step after it. (the module that has it, a note)."""
    material, colour = given.get('material', ''), given.get('colour', '')
    inputs = {str(row.get('name')) for row in _class(context, _module(context, name)).inputs}
    if set(given) <= inputs:      # a component, or a part file that takes them: written on the part itself
        _run(context, 'module.edit', {'name': name, 'bindings': {key: f'"{value}"' for key, value in given.items()}})
        return name, ''
    solids = _standing(context, name)
    if len(solids) != 1:
        raise ToolError(f'{name} gives {len(solids)} solids.', hint=f'Group them as one part with one look: part_component(bodies=["{name}"], name="...", material="{material or "Steel"}", colour="{colour or "grey"}").')
    before, kind = _names_now(context), 'AssignMaterial' if material else 'BodyAppearance'
    _insert(context, f'Geometry.Operations.{kind}', {'solid': solids[0], **given}, _free(context, f'{name}_{"material" if material else "look"}'), None)
    made = _shown(context, _added(context, before))
    return made, f'Later steps that need the part with it read {made}.solid.'


def _finish_name(said: str) -> str:
    """A finish as the library names it: "brushed" is brushed metal. Seven finishes were guessed and refused one by one (2027-01-02)."""
    from mtstudio.kernel.ops.finish import FINISHES
    low = said.lower().replace('anodized', 'anodised').replace('matt ', 'matte ').strip()
    found = [name for name in FINISHES if name == low] or [name for name in FINISHES if low in name.split()] or [name for name in FINISHES if name.split()[0] in low.split()]
    if len(found) != 1:
        raise ToolError(f'There is no finish {said!r}.', hint='Finishes: ' + ', '.join(FINISHES) + '. Leave it out for the plain material.', suggestions=list(FINISHES))
    return found[0]


def _material(context, part, material='', colour='', finish=''):
    name = _part(context, part)
    given = {key: str(value).strip() for key, value in (('material', material), ('colour', colour), ('finish', finish)) if _said(value)}
    if not given:
        raise ToolError('Give the material, the colour or the finish.', hint='part_material(part="bracket", material="Aluminium 6061")')
    if 'finish' in given:
        given['finish'] = _finish_name(given['finish'])
    made, note = _look(context, name, given)
    return _answer(context, made, {'did': f'Set {", ".join(given)} on {name}', **({'note': note} if note else {})})


def register_tools():
    register(Tool('assembly.state', 'How the assembly is held', 'Read the open assembly as parts and mates: each part and how it is held (fixed, mated, placed by coordinates, free), '
                  'what it is mated onto, the motion each mate leaves, the parts list, and what to change. Look here before and after mating.', (),
                  _state, access='propose', returns='{parts: [{name, class, held, on}], mates: [{name, part, onto, joint, leaves}], base, to_change, parts_list}', example='assembly_state()'))
    register(Tool('assembly.attach', 'Move a part onto another', 'Move a part onto a face of another part and hold it there, in one step. Name a face of each by the side it is on in its own '
                  'file: lid.bottom, box.top, also front, back, left, right, round (the outside of a shaft) and wall (the inside of a hole). joint says what can still move: fix nothing, '
                  'hinge a turn, slide a slide, mate only what the two faces stop (add a second for a pin: round in wall, then bottom on top).',
                  (Param('part', 'string', 'The part that moves, with its face: lid.bottom'), Param('to', 'string', 'The part it goes onto, with its face: box.top'),
                   Param('joint', 'string', 'fix (default), hinge, slide or mate', False, JOINTS, default='fix'),
                   Param('how', 'string', 'on (flat against flat), in (round into a hole), or flush with, tangent to, parallel to, square to; worked out when left out', False, ('', *HOW)),
                   Param('turn', 'value', 'Turned by this angle, such as 90 deg', False, default=''), Param('by', 'value', 'Off the face by this distance, such as 5 mm. For a slide, how far it stands from where the middles of the two faces meet: without it the part is moved there', False, default=''),
                   Param('start', 'value', 'hinge or slide: the first stop, such as 0 deg', False, default=''), Param('stop', 'value', 'hinge or slide: the last stop, such as 110 deg', False, default=''),
                   Param('along', 'string', 'slide: the edge it runs along, such as rail.edge(top, front)', False), Param('flipped', 'boolean', 'Turn the part over', False, default=False)),
                  _attach, access='propose', returns='{made, line, leaves, parts, build_says}',
                  aliases=(('onto', 'to'), ('on', 'to'), ('kind', 'joint'), ('type', 'joint'), ('angle', 'turn'), ('offset', 'by'), ('distance', 'by')),
                  example='assembly_attach(part="lid.bottom", to="box.top", joint="fix")'))
    register(Tool('assembly.place', 'Place or fix a part', 'Put a part somewhere by numbers (dx, dy, dz, and angle about z), or fix it as the base part that the others are mated onto. '
                  'A part that touches another is better attached to it (assembly_attach), so it follows.',
                  (Param('part', 'string', 'The part, such as frame'), Param('dx', 'value', 'Along x, such as 100 mm', False, default=''), Param('dy', 'value', 'Along y', False, default=''),
                   Param('dz', 'value', 'Along z', False, default=''), Param('angle', 'value', 'About z, such as 90 deg', False, default=''),
                   Param('fixed', 'value', 'true: the base part, which does not move; false: free to move', False, default='')),
                  _place, access='propose', returns='{made, did, parts, build_says}', aliases=(('name', 'part'), ('component', 'part'), ('grounded', 'fixed'), ('turn', 'angle')),
                  example='assembly_place(part="frame", fixed=true)'))
    register(Tool('assembly.repeat', 'Repeat a part', 'Copies of a part of the assembly, which follow the first: row (a step dx, dy, dz), circular (round an upright axis through cx, cy), '
                  'curve (along a path), holes (one in every like hole) or mirror (its mirror image). Mate the first one, then repeat it. For a feature inside a part use part_pattern or part_mirror.',
                  (Param('part', 'string', 'The part to repeat, such as wheel'), Param('kind', 'string', 'row (default), circular, curve, holes or mirror', False, KINDS, default='row'),
                   Param('count', 'integer', 'How many in all, the first one included (not for holes and mirror)', False, default=0),
                   Param('dx', 'value', 'row: the step along x, such as 80 mm', False, default=''), Param('dy', 'value', 'row: the step along y', False, default=''), Param('dz', 'value', 'row: the step along z', False, default=''),
                   Param('angle', 'value', 'circular: between neighbours, such as 60 deg (default: evenly round)', False, default=''),
                   Param('cx', 'value', 'circular: where the axis stands, x (default 0)', False, default=''), Param('cy', 'value', 'circular: where the axis stands, y (default 0)', False, default=''),
                   Param('path', 'string', 'curve: a curve output, such as route.curve', False), Param('spacing', 'value', 'curve: between copies, such as 50 mm', False, default=''),
                   Param('hole_on', 'string', 'holes: the part with the holes', False), Param('hole_at', 'string', 'holes: the Pick(...) of the hole the part stands in (view_select gives it)', False),
                   Param('plane', 'string', 'mirror: YZ (default), XZ or XY', False, default='YZ'), Param('offset', 'value', 'mirror: the plane moved out by this much', False, default=''),
                   Param('hand', 'string', 'mirror: opposite (default, the mirror image), or copy or turned (the same part again)', False, ('', 'opposite', 'copy', 'turned')),
                   Param('count2', 'integer', 'row: a grid, this many in the second direction (separate parts)', False, default=0),
                   Param('dx2', 'value', 'grid: the second step along x', False, default=''), Param('dy2', 'value', 'grid: the second step along y', False, default=''), Param('dz2', 'value', 'grid: the second step along z', False, default=''),
                   Param('colours', 'value', 'A colour for each in turn, as a list, the first one included: separate parts, each with its own', False, default=''),
                   Param('separate', 'boolean', 'Copies that are parts of their own, each with its own colour and sizes (default false)', False, default=False)),
                  _repeat, access='propose', returns='{made, did, all_made, parts, build_says}',
                  aliases=(('name', 'part'), ('component', 'part'), ('type', 'kind'), ('number', 'count'), ('instances', 'count')),
                  example='assembly_repeat(part="wheel", kind="row", count=4, dx="80 mm")'))
    register(Tool('assembly.explode', 'Exploded view', 'Make, change or remove a named exploded view. With no steps each mated part comes off along its mate; steps say which parts move where. '
                  'The model itself does not change.',
                  (Param('name', 'string', 'The name of the view (default Exploded)', False), Param('distance', 'value', 'How far each part comes off, such as 50 mm', False, default=''),
                   Param('steps', 'value', 'Your own steps, in order: [{"parts": ["lid"], "move": [0, 0, 40]}] in mm; turn (deg) and axis are optional', False, default=''),
                   Param('remove', 'boolean', 'Remove the view of that name', False, default=False)),
                  _explode, access='propose', returns='{did, exploded_views}', aliases=(('delete', 'remove'), ('view', 'name')), example='assembly_explode(name="Service", distance="40 mm")'))
    register(Tool('assembly.group', 'Make a sub-assembly', 'Put parts, with the mates between them, in a sub-assembly: a file of its own in the project, with one instance in their place. '
                  'Refused if a part would move.',
                  (Param('parts', 'value', 'The parts, as a list or comma separated'), Param('name', 'string', 'The sub-assembly\'s name: a capital first, such as WheelSet')),
                  _group, access='propose', returns='{made, did, created, parts}', aliases=(('names', 'parts'), ('components', 'parts'), ('class_name', 'name')),
                  example='assembly_group(parts=["axle", "wheel"], name="WheelSet")'))
    register(Tool('assembly.ungroup', 'Dissolve a sub-assembly', 'Take a sub-assembly apart: its parts and mates are written into this assembly in its place. Its own file is kept.',
                  (Param('part', 'string', 'The sub-assembly in this file, such as wheel_set'),),
                  _ungroup, access='propose', returns='{did, all_made, parts}', aliases=(('name', 'part'), ('component', 'part')), example='assembly_ungroup(part="wheel_set")'))
    register(Tool('assembly.fasten', 'Screws in holes', 'Put screws, with their washers and nuts, through the holes the parts already have: the size and the length come from the holes and the '
                  'parts. With no hole_at every hole of the first part that goes on into the next is filled. They stand in the holes, so they need no mate.',
                  (Param('parts', 'value', 'The parts the screws go through, the one under the head first'),
                   Param('hole_at', 'string', 'A Pick(...) on one hole (view_select gives it): that hole and those like it', False), Param('hole_on', 'string', 'The part that hole is in (default: the first)', False),
                   Param('every', 'boolean', 'false: only the hole given', False, default=True), Param('size', 'string', 'M3 to M20 (default: from the holes)', False, default='auto'),
                   Param('head', 'string', 'The head, such as socket head, hex head or countersunk (default: from the holes)', False, default='auto'),
                   Param('washers', 'string', 'both, under the head, under the nut or none (default auto)', False, default='auto'),
                   Param('nut', 'string', 'hex nut, lock nut or none (default auto)', False, default='auto'),
                   Param('grade', 'string', 'Such as 8.8 or A2-70', False), Param('name', 'string', 'A name for what is made (optional)', False)),
                  _fasten, access='propose', returns='{made, through, pieces, parts, build_says}', aliases=(('joined', 'parts'), ('solids', 'parts'), ('thread', 'size')),
                  example='assembly_fasten(parts=["cover", "box"])'))
    register(Tool('part.material', 'Give a part its material', 'Set the material of one part or body, and with it its weight; colour and finish are optional. Built-in materials include Steel, '
                  'Stainless Steel, Aluminium 6061, Brass, Nylon, ABS Plastic, Rubber and Oak.',
                  (Param('part', 'string', 'The part or body, such as bracket'), Param('material', 'string', 'Such as Steel or Oak', False), Param('colour', 'string', '#rrggbb or a colour name', False),
                   Param('finish', 'string', 'Such as matte paint, satin, brushed metal or anodised', False)),
                  _material, access='propose', returns='{made, did, parts, build_says}', aliases=(('body', 'part'), ('solid', 'part'), ('name', 'part'), ('color', 'colour')),
                  example='part_material(part="bracket", material="Aluminium 6061")'))


ASSEMBLY_TOOLS = ['assembly.state', 'assembly.attach', 'assembly.place', 'assembly.repeat', 'assembly.explode', 'assembly.group', 'assembly.ungroup', 'assembly.fasten', 'part.material']
EDITS = {name for name in ASSEMBLY_TOOLS if name != 'assembly.state'}

register_tools()
