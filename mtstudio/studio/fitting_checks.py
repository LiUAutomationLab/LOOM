"""Which checks of the Analysis workspace fit what is open: one set of rules for the Browser's Checks tab and for the agents (2026-12-24).

    fitting(meshes, source)     {'what', 'checks': [{'kind', 'why', 'text'?, 'ask'?}], 'cannot': {kind: why}, 'look'} from facts the build already has. It reads no shape, so it
                                costs nothing when a file opens. `look` says one solid may still be a bent plate drawn as a solid
    look_closer(fit, meshes)    the same after reading that one solid (kernel/bent_sheet.py): asked for by Analysis and the agents only
    as_sheet(meshes, yes)       the parts Sheet check reads: those drawn with Sheet Metal, and bent plates a person said to check as sheet
    for_agent(fit)              the same list with evaluator ids, short enough for a small model

The rules follow the shape and the MT code: how many solids, a sheet record, the Process property, the material, tolerances. A check that does not
fit is only left off the list: the ribbon still has it, and one that cannot run says why in its answer. How a part is made is read as
kernel/part_recognition.py reads it when it is stated (branch build-tab); nothing is guessed here, except that a plastic part gets both plastic checks.
"""
from __future__ import annotations

import json
import re
import time

EVALUATORS = {'interference': 'geometry.interference', 'hole-alignment': 'assembly.holes', 'stability': 'geometry.stability', 'sheet-check': 'sheet.manufacturability',
              'thickness': 'geometry.wall', 'geometry': 'model.repair', 'draft': 'surface.draft', 'print-check': 'print.check', 'tolerance-status': 'tolerance.status'}
MOULDED, PRINTED = re.compile(r'mou?ld|\bcast', re.I), re.compile(r'print|additive', re.I)
PLASTIC = re.compile(r'\b(?:abs|pla|petg|nylon|pa ?12|pa ?6|tpu|asa|pom|pmma|hdpe|ldpe|pvc|peek|pet)\b|plastic|poly(?:prop|carb|eth|am|sty)|acrylic|resin', re.I)
DRAFTED = re.compile(r'\bmodule\s+[\w.]*\b(?:DraftFaces|DraftWall|ExtrudeDrafted|MouldLifter|ShutOffMould)\b')
TOLERANCE = re.compile(r'\btol:|\btolerance\b|±|\+/-')
ROLE = re.compile(r'\brole\s+(\w+)\s*;')
LOOK_SECONDS = 20.0      # the most Sheet check spends on reading the shapes of a large assembly


def source_of(context) -> str:
    """The text a harness context measures: the draft's, else the file's."""
    if context.source is not None:
        return context.source
    try:
        return (context.root / context.source_path).read_text(encoding='utf-8-sig')
    except OSError:
        return ''


def _said(mesh, key):
    return str((mesh.get('properties') or {}).get(key) or '')


def _toleranced(meshes, source):
    if any(row.get('kind') not in ('finish', None) for mesh in meshes for row in mesh.get('face_marks') or []):
        return True
    if not TOLERANCE.search(source or ''):      # most files: the text is not read twice
        return False
    from mtstudio.studio.size_tolerances import toleranced_sizes
    return bool(toleranced_sizes(source))


def _solids(meshes):
    return [mesh for mesh in meshes or [] if mesh.get('closed', True) and ('build' in mesh or 'volume' in mesh)]


def fitting(meshes, source='') -> dict:
    solids = _solids(meshes)
    if not solids:
        return {'what': 'nothing', 'checks': [], 'cannot': dict.fromkeys(EVALUATORS, 'There is no solid to check yet.'), 'look': False}
    count, role = len(solids), ROLE.search(source or '')
    assembly = bool(role and role[1] == 'Assembly') and count > 1
    sheets = sum(isinstance(mesh.get('sheet'), dict) for mesh in solids)
    checks, cannot = [], {}
    add = lambda kind, why: checks.append({'kind': kind, 'why': why})
    if count > 1:
        add('interference', 'Do any parts overlap?')
        add('hole-alignment', 'Holes that carry on from one part into the next')
    else:
        cannot.update(dict.fromkeys(('interference', 'hole-alignment'), 'Needs two or more parts: this model has one.'))
    if assembly:
        add('stability', 'Does it stand, or tip over?')
    if sheets:
        add('sheet-check', 'Bends and holes against the sheet rule')
    if not assembly:
        if sheets < count:
            add('thickness', 'The thinnest wall, and where')
        add('geometry', 'A valid, closed shape')
        process, materials = ' '.join(_said(mesh, 'Process') for mesh in solids), ' '.join(str(mesh.get('material') or '') for mesh in solids)
        plastic = not process.strip() and bool(PLASTIC.search(materials))
        if MOULDED.search(process) or DRAFTED.search(source or '') or plastic:
            add('draft', 'It is plastic and its Process is not set: will it leave the mould?' if plastic and not DRAFTED.search(source or '') else 'It is moulded or cast: will it leave the mould?')
        if PRINTED.search(process) or plastic:
            add('print-check', 'It is plastic and its Process is not set: supports, bed and thin walls' if plastic else 'It is 3D printed: supports, bed and thin walls')
    if _toleranced(solids, source):
        add('tolerance-status', 'The code has tolerances: which faces have one?')
    return {'what': 'assembly' if assembly else 'sheet' if sheets == count else 'part' if count == 1 else 'parts', 'checks': checks, 'cannot': cannot,
            'look': count == 1 and not sheets and _may_be_plate(solids[0])}


def _may_be_plate(mesh):
    """Not a part that says it is something else: a bought part, a member cut to length, a pipe."""
    return not (_said(mesh, 'Cut length') or _said(mesh, 'Standard') or _said(mesh, 'Wire') or isinstance(mesh.get('pipe_part'), dict)
                or re.search(r'\.Parts\.(?:Bought|Fasteners)\.', str(mesh.get('part_file') or ''), re.I) or re.search(r'bought|purchas', _said(mesh, 'Process'), re.I))


_read: dict[str, object] = {}      # the recipe of a solid: what bent_sheet found in it


def bent(mesh):
    """bent_sheet() of one body, remembered by its recipe: a part used many times, or asked about again, is read once."""
    from mtstudio.kernel.bent_sheet import Found, bent_sheet
    from mtstudio.kernel.geometry_kernel import shape_of
    key = json.dumps(mesh.get('build'), sort_keys=True, default=str)
    if key not in _read:
        try:
            found = bent_sheet(shape_of(mesh), mesh.get('volume'))
        except (ValueError, KeyError, TypeError, RuntimeError, ZeroDivisionError) as error:
            found = Found(None, f'Its shape could not be read: {error}')
        if len(_read) > 500:
            _read.clear()
        _read[key] = found
    return _read[key]


def look_closer(fit, meshes) -> dict:
    if not fit.get('look'):
        return fit
    solid = _solids(meshes)[0]
    found = bent(solid)
    if found.sheet is None:
        return {**fit, 'look': False}
    row = {'kind': 'sheet-check', 'why': f'It looks like a bent sheet: {found.why}', 'text': found.why, 'ask': True}
    return {**fit, 'what': 'bent plate', 'checks': [row, *fit['checks']], 'look': False}


def as_sheet(meshes, yes=()):
    """(the parts to check, [{'part', 'text', 'count'}] to ask about, why nothing was found). `yes`: the names a person said to check as sheet metal, or True for all."""
    chosen, ask, why, started = [], [], '', time.monotonic()
    solids = [mesh for mesh in meshes if mesh.get('build') is not None]
    for index, mesh in enumerate(solids):
        if isinstance(mesh.get('sheet'), dict):
            chosen.append(mesh)
            continue
        if not _may_be_plate(mesh):
            continue
        if time.monotonic() - started > LOOK_SECONDS:
            why = f'Stopped looking for bent plates after {index} of {len(solids)} parts.'
            break
        found, label = bent(mesh), str(mesh.get('label') or mesh.get('id') or f'part {index + 1}')
        if found.sheet is None:
            if len(solids) == 1:
                why = f'It is not drawn with Sheet Metal, and it is not clearly a bent sheet. {found.why}' if found.near else f'Not a sheet-metal part. {found.why}'
        elif yes is True or label in yes:
            chosen.append({**mesh, 'label': label, 'sheet': found.sheet})
        else:
            same = next((row for row in ask if (row['part'], row['text']) == (label, found.why)), None)
            if same:      # a part used twice is one question
                same['count'] += 1
            else:
                ask.append({'part': label, 'text': found.why, 'count': 1})
    return chosen, ask, why


def for_agent(fit) -> dict:
    """{'open', 'fits': [{'evaluator', 'why'}], 'does_not_fit': {evaluator: why}} for a model: some 150 tokens."""
    row = lambda item: {'evaluator': EVALUATORS[item['kind']], 'why': item['why'] + ('. Ask the person first; on a yes, args {"as_sheet": true}' if item.get('ask') else '')}
    return {'open': fit['what'], 'fits': [row(item) for item in fit['checks']], **({'does_not_fit': {EVALUATORS[kind]: why for kind, why in fit['cannot'].items()}} if fit['cannot'] and fit['checks'] else {}),
            **({} if fit['checks'] else {'why': 'There is no solid to check yet.'})}


def instead(fit, kind) -> str:
    """One line for a check that does not fit: what does."""
    names = [EVALUATORS[item['kind']] for item in fit['checks'] if item['kind'] != kind][:3]
    return f' Checks that fit this model: {", ".join(names)}.' if names else ''
