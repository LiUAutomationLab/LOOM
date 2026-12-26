"""MT drawing documents (`role Document; profile draw;`), MT_DRAWINGS.md build phase 2.

A drawing is an MT document (MT_DOCUMENTS.md) of profile `draw`: the same container as a specification or a
report (descriptor and `about`), plus the drawing's own blocks (sheet, part, views, notes). This module parses
those into a plain dict and reports problems with line numbers; `mtstudio.studio.studio_drawings` renders it.

    MT BracketDrawing {
      descriptor {
        role Document; profile draw; genre description;
        id "BR-001"; title "Mounting bracket"; revision A; status draft; date "2026-11-12";
        drawnBy "Oscar"; approvedBy "";
      }
      about { object CadTools.SheetMetalBracketDemo; level type; }   // the subject: the model the sheet draws
      about { summary "Production drawing of the bent bracket."; }
      sheet { size A4; orientation portrait; standard ISO; projection first; scale auto;
              template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden on; }
      part { material from subject; mass from subject; finish "Zinc plated Fe/Zn 8"; }
      views { view V1 front; view V2 top; view V3 left; view V4 iso scale 1:2; }
      notes { note "Remove all burrs."; note "Break sharp edges 0.2 mm max."; }
    }

`views standard;` (or no views block) asks for the standard views of the sheet's projection plus an isometric.
`views { harness; }` draws the wiring harness of the model as a board instead: laid flat, with its wire list and pin tables.
`views { piping; }` draws a pipe line of the model as a piping isometric with its parts list and cut lengths; `piping "CW-001";` chooses the line.
Blocks for later phases (`annotations`, sections and details inside `views`) are accepted and reported as planned,
so a drawing written for a later phase still opens.
"""
import json
import re
from pathlib import Path

from mtstudio.language.mt_descriptor import class_parts
from mtstudio.language.mt_source_document import mask, quoted_text, sections, statements

DIRECTIONS = ('front', 'top', 'bottom', 'left', 'right', 'back', 'iso', 'exploded')   # exploded: an isometric view with the components moved apart
SIZES = ('A0', 'A1', 'A2', 'A3', 'A4', 'A', 'B', 'C', 'D', 'E')      # A to E: the inch papers of ASME Y14.1
TEMPLATES = ('TitleBlock.ISO7200', 'TitleBlock.ASME')
DESCRIPTOR_FIELDS = {'id', 'title', 'subtitle', 'revision', 'status', 'drawnBy', 'checkedBy', 'approvedBy', 'date', 'owner',
                     'documentType', 'reference', 'language', 'cageCode'}
# container fields of every MT document (MT_DOCUMENTS.md 4.1) that a drawing may carry and does not draw
CONTAINER_FIELDS = {'genre', 'phase', 'origin', 'issuer', 'informationKind', 'supersedes', 'contentAuthority', 'version'}
STATUSES = ('draft', 'in-review', 'released', 'superseded', 'withdrawn', 'as-received', 'archived', 'live')   # as MT_DOCUMENTS
STATUS_LABELS = {'draft': 'Draft', 'in-review': 'In review', 'released': 'Released', 'superseded': 'Superseded',
                 'withdrawn': 'Withdrawn', 'as-received': 'As received', 'archived': 'Archived', 'live': 'Live'}
SHEET_FIELDS = {'size', 'orientation', 'standard', 'projection', 'scale', 'template', 'units', 'generalTolerance', 'hidden', 'iso', 'spacing'}
PART_FIELDS = {'number', 'material', 'mass', 'finish', 'stock', 'edges', 'after'}      # after: the step the model is drawn after (drawing_stage.py)
PLANNED_BLOCKS = {'tables': 'phase 7 (tables)'}
DIMENSION_MODES = ('auto', 'overall', 'none')
PLANNED_ANNOTATIONS = set()      # what a person places by hand: mt_drawing_hand.py
PLANNED_VIEWS = {'breakout': 'phase 4, next slice', 'crop': 'later', 'flat': 'phase 7', 'overlay': 'later'}
AUTO_OPTIONS = ('sections', 'details', 'breaks', 'auxiliary', 'flat')      # views { sections auto; details none; breaks auto; auxiliary auto; }

_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|//[^\n]*|/\*.*?\*/|\([^()]*\)|\d+(?:\.\d+)?\s*:\s*\d+(?:\.\d+)?|-?\d+(?:\.\d+)?(?:\s*(?:mm|cm|m)\b)?|[A-Za-z_][\w.\-]*|\S', re.S)


from mtstudio.language.mt_drawing_hand import KINDS as HAND_KINDS, read as read_hand      # noqa: E402


class DrawingError(ValueError):
    pass


def is_drawing(source):
    """True when the source is a drawing: an MT document of profile draw (the one test is mtstudio.documents.role)."""
    from mtstudio.documents.role import is_drawing_source
    return is_drawing_source(source)


def is_document(source):
    """True for any MT document (`role Document`): such files are not classes and stay out of the catalog."""
    from mtstudio.documents.role import is_document_source
    return is_document_source(source)


def _line(source, offset):
    return source.count('\n', 0, offset) + 1


def _tokens(statement):
    text = statement.strip()
    text = text[:-1] if text.endswith(';') else text
    return [m.group(0) for m in _TOKEN.finditer(text) if not m.group(0).startswith(('//', '/*'))]


def _unquote(token):
    if len(token) >= 2 and token[0] == token[-1] == '"':
        return quoted_text(token[1:-1])
    return token


def _length_mm(token):
    match = re.fullmatch(r'(-?\d+(?:\.\d+)?)\s*(mm|cm|m)?', token.strip())
    if not match:
        raise DrawingError(f'Expected a length such as 120 mm, not {token!r}')
    value = float(match.group(1))
    return value * {'mm': 1.0, 'cm': 10.0, 'm': 1000.0, None: 1.0}[match.group(2)]


def _scale(token):
    match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)', token)
    if not match:
        raise DrawingError(f'Expected a scale such as 1:2, not {token!r}')
    return f'{match.group(1)}:{match.group(2)}'


def _point(token):
    if not (token.startswith('(') and token.endswith(')')):
        raise DrawingError(f'Expected a point such as (120 mm, 80 mm), not {token!r}')
    parts = [part.strip() for part in token[1:-1].split(',')]
    if len(parts) != 2:
        raise DrawingError(f'A sheet point has two coordinates, not {token!r}')
    return _length_mm(parts[0]), _length_mm(parts[1])


def _length3(token):
    if not (token.startswith('(') and token.endswith(')')):
        raise DrawingError(f'Expected a model point such as (30 mm, 12 mm, 5 mm), not {token!r}')
    parts = [part.strip() for part in token[1:-1].split(',')]
    if len(parts) != 3:
        raise DrawingError(f'A model point has three coordinates, not {token!r}')
    return tuple(_length_mm(part) for part in parts)


def _vector3(token):
    if not (token.startswith('(') and token.endswith(')')):
        raise DrawingError(f'Expected a direction such as (0, 1, 1), not {token!r}')
    try:
        vector = tuple(float(part) for part in token[1:-1].split(','))
    except ValueError:
        raise DrawingError(f'A direction is three numbers, not {token!r}')
    if len(vector) != 3 or not any(vector):
        raise DrawingError(f'A direction is three numbers that are not all zero, not {token!r}')
    return vector


def _hand_view(tokens, line):
    """The statements that place a view by hand, one form each (every length is in mm, model coordinates):
        section A of V1 at x 30 mm;                                  a cutting plane across axis x through 30 mm
        detail B of V1 at (30 mm, 12 mm, 5 mm) radius 6 mm scale 5:1;   an enlarged disc (scale is optional)
        auxiliary C of V1 normal (0, 1, 1);                          a view looking along the given direction
        broken x from 40 mm to 160 mm;                               a stretch left out of every view that shows axis x"""
    kind, rest = tokens[0], tokens[1:]

    def letter():
        value = rest.pop(0) if rest else ''
        if not re.fullmatch(r'[A-Z]', value):
            raise DrawingError(f'a {kind} is named by one capital letter, not {value!r}')
        return value

    def of():
        if rest[:1] != ['of'] or len(rest) < 2:
            raise DrawingError(f'write which view it is taken from: {kind} A of V1 ...')
        rest.pop(0)
        return rest.pop(0)

    if kind == 'broken':
        if len(rest) != 5 or rest[0] not in ('x', 'y', 'z') or rest[1] != 'from' or rest[3] != 'to':
            raise DrawingError('a break is written: broken x from 40 mm to 160 mm;')
        lo, hi = _length_mm(rest[2]), _length_mm(rest[4])
        if hi <= lo:
            raise DrawingError('a break runs from the smaller coordinate to the larger')
        return {'axis': rest[0], 'lo': lo, 'hi': hi, 'line': line}
    entry = {'letter': letter(), 'parent': of(), 'line': line}
    if kind == 'section':
        if len(rest) != 3 or rest[0] != 'at' or rest[1] not in ('x', 'y', 'z'):
            raise DrawingError('a section is written: section A of V1 at x 30 mm;')
        entry.update(axis=rest[1], value=_length_mm(rest[2]))
    elif kind == 'detail':
        if len(rest) < 4 or rest[0] != 'at' or rest[2] != 'radius':
            raise DrawingError('a detail is written: detail B of V1 at (30 mm, 12 mm, 5 mm) radius 6 mm scale 5:1;')
        entry.update(centre=_length3(rest[1]), radius=_length_mm(rest[3]))
        if rest[4:]:
            if len(rest) != 6 or rest[4] != 'scale':
                raise DrawingError('after the radius comes only: scale 5:1')
            entry['scale'] = _scale(rest[5])
        if entry['radius'] <= 0:
            raise DrawingError('a detail needs a radius above zero')
    else:
        if len(rest) != 2 or rest[0] != 'normal':
            raise DrawingError('an auxiliary view is written: auxiliary C of V1 normal (0, 1, 1);')
        entry['normal'] = _vector3(rest[1])
    return entry


def _flag(token):
    if token in ('on', 'true', 'yes'):
        return True
    if token in ('off', 'false', 'no'):
        return False
    raise DrawingError(f'Expected on or off, not {token!r}')


def parse_drawing(source):
    """Parse a drawing document. Returns {name, descriptor, subject, sheet, part, views, notes, summary, problems,
    warnings}. Problems are errors that stop the drawing rendering; warnings are not."""
    problems, warnings = [], []
    declaration = re.match(r'\s*MT\s+([A-Za-z_]\w*)', mask(source).lstrip('﻿'))
    result = {'name': declaration.group(1) if declaration else '', 'descriptor': {}, 'subject': None, 'sheet': {}, 'part': {},
              'views': None, 'notes': [], 'summary': '', 'dimensions': 'auto', 'ordinates': False, 'bom': True, 'welds': True, 'interfaces': True, 'flat': 'auto', 'references': [], 'sections': 'auto', 'details': 'auto', 'breaks': 'auto', 'auxiliary': 'auto',
              'hand': {'sections': [], 'details': [], 'auxiliary': [], 'broken': []}, 'problems': problems, 'warnings': warnings}
    try:
        blocks = sections(source)
    except ValueError as exc:
        problems.append(f'line {_line(source, 0)}: {exc}')
        return result

    def each(block):
        offset = block['open'] + 1
        body = block['body']
        try:
            rows = statements(body)
        except ValueError as exc:
            problems.append(f'line {_line(source, offset)}: {block["name"]}: {exc}')
            return
        cursor = 0
        for row in rows:
            at = body.find(row, cursor)
            cursor = at + len(row)
            clean = mask(row).strip()
            if not clean:
                continue
            yield _line(source, offset + at + (len(row) - len(row.lstrip()))), row

    names = {b['name'] for b in blocks}
    if 'descriptor' not in names:
        problems.append('line 1: a drawing needs a descriptor block with role Document; profile draw;')
    for block in blocks:
        name = 'about' if block['word'] == 'about' else block['name']      # `about` and the older `naturalLanguage` have one id; here they say different things
        if name == 'descriptor':
            for line, row in each(block):
                tokens = _tokens(row)
                if not tokens:
                    continue
                key, values = tokens[0], tokens[1:]
                try:
                    if key == 'role':
                        if values != ['Document']:
                            raise DrawingError('role must be Document')
                    elif key == 'profile':
                        if values != ['draw']:
                            raise DrawingError('a drawing is a document of profile draw')
                    elif key == 'kind':
                        raise DrawingError('drawings say `profile draw;` (the documents container), not `kind Drawing;`')
                    elif key == 'subject':
                        raise DrawingError('the model a drawing draws is written `about { object Project.Model; level type; }`, '
                                           'not `subject` in the descriptor')
                    elif key in CONTAINER_FIELDS:
                        result['descriptor'][key] = ' '.join(_unquote(v) for v in values)
                    elif key in DESCRIPTOR_FIELDS:
                        value = ' '.join(_unquote(v) for v in values)
                        if key == 'status' and value not in STATUSES:
                            raise DrawingError(f'status must be one of {", ".join(STATUSES)}')
                        result['descriptor'][key] = value
                    else:
                        warnings.append(f'line {line}: descriptor field {key!r} is not used by drawings')
                except DrawingError as exc:
                    problems.append(f'line {line}: {exc}')
        elif name == 'about':
            for line, row in each(block):
                tokens = _tokens(row)
                try:
                    if tokens[:1] == ['object'] and len(tokens) == 2:
                        if tokens[1].startswith('"'):
                            raise DrawingError('a drawing is about a model class, written without quotes: object CadTools.Bracket;')
                        result['subject'] = tokens[1]
                    elif tokens[:1] == ['summary'] and len(tokens) > 1:
                        result['summary'] = _unquote(tokens[1])
                    elif tokens[:1] == ['level'] and len(tokens) == 2:
                        if tokens[1] != 'type':
                            raise DrawingError('a drawing is about a model type: level type;')
                    else:
                        raise DrawingError('about says what the drawing shows and names the model it draws: about { summary "..."; object Project.Model; level type; }')
                except DrawingError as exc:
                    problems.append(f'line {line}: {exc}')
        elif name == 'naturalLanguage':
            for line, row in each(block):
                tokens = _tokens(row)
                if tokens[:1] == ['summary'] and len(tokens) > 1:
                    result['summary'] = _unquote(tokens[1])
        elif name == 'sheet':
            for line, row in each(block):
                tokens = _tokens(row)
                key, values = tokens[0], tokens[1:]
                try:
                    if key not in SHEET_FIELDS:
                        raise DrawingError(f'unknown sheet field {key!r} (known: {", ".join(sorted(SHEET_FIELDS))})')
                    if len(values) != 1:
                        raise DrawingError(f'sheet {key} takes one value')
                    value = _unquote(values[0])
                    if key == 'size' and value != 'auto' and value.upper() not in SIZES:
                        raise DrawingError(f'size must be auto or one of {", ".join(SIZES)}')
                    if key == 'size' and value != 'auto':
                        value = value.upper()
                    if key == 'orientation' and value not in ('landscape', 'portrait', 'auto'):
                        raise DrawingError('orientation must be landscape or portrait')
                    if key == 'projection' and value not in ('first', 'third'):
                        raise DrawingError('projection must be first or third')
                    if key == 'standard' and value not in ('ISO', 'ASME'):
                        raise DrawingError('standard must be ISO or ASME')
                    if key == 'scale' and value != 'auto':
                        value = _scale(value)
                    if key == 'template' and value not in TEMPLATES:
                        raise DrawingError(f'template must be one of {", ".join(TEMPLATES)}')
                    if key == 'units' and value != 'mm':
                        raise DrawingError('drawings are in millimetres (units mm)')
                    if key in ('hidden', 'iso'):
                        value = _flag(value)
                    if key == 'spacing':
                        try:
                            value = float(value)
                        except ValueError:
                            raise DrawingError('spacing is a number from 0.8 to 2.5 (1 is the default; more puts more room between views)')
                        if not 0.8 <= value <= 2.5:
                            raise DrawingError('spacing is a number from 0.8 to 2.5 (1 is the default; more puts more room between views)')
                    result['sheet'][key] = value
                except DrawingError as exc:
                    problems.append(f'line {line}: {exc}')
            if 'projection' not in result['sheet']:
                result['sheet']['projection'] = 'third' if result['sheet'].get('standard') == 'ASME' else 'first'
        elif name == 'part':
            for line, row in each(block):
                tokens = _tokens(row)
                key, values = tokens[0], tokens[1:]
                if key not in PART_FIELDS:
                    problems.append(f'line {line}: unknown part field {key!r} (known: {", ".join(sorted(PART_FIELDS))})')
                    continue
                if values == ['from', 'subject'] and key != 'after':
                    result['part'][key] = {'from': 'subject'}
                elif len(values) == 1:
                    result['part'][key] = _unquote(values[0])
                else:
                    problems.append(f'line {line}: part {key} takes a quoted value or "from subject"')
        elif name == 'views':
            views, seen = [], set()
            for line, row in each(block):
                tokens = _tokens(row)
                if tokens == ['standard'] or tokens == ['auto']:
                    result['views'] = None
                    continue
                if tokens == ['harness']:          # the sheet of a wiring harness: the board, the wires and the pins (kernel/harness_sheet.py)
                    result['harness'] = True
                    continue
                if tokens[0] == 'piping':          # the isometric of a pipe line (kernel/geometry_pipe_iso.py)
                    if len(tokens) > 2:
                        problems.append(f'line {line}: write piping; or piping "the line tag"; for one line. Make a second drawing for another')
                    elif result.get('piping') is not None:
                        problems.append(f'line {line}: a sheet has one piping isometric: make a second drawing for another line')
                    else:
                        result['piping'] = _unquote(tokens[1]) if len(tokens) == 2 else ''
                    continue
                if tokens[:1] and tokens[0] in AUTO_OPTIONS and (tokens[0] != 'auxiliary' or len(tokens) <= 2):
                    if len(tokens) != 2 or tokens[1] not in ('auto', 'none'):
                        problems.append(f'line {line}: {tokens[0]} is auto or none')
                    else:
                        result[tokens[0]] = tokens[1]
                    continue
                kind = tokens[0]
                if kind in ('section', 'detail', 'auxiliary', 'broken'):
                    try:
                        entry = _hand_view(tokens, line)
                        letters = [e['letter'] for k in ('sections', 'details', 'auxiliary') for e in result['hand'][k]]
                        if entry.get('letter') in letters:
                            raise DrawingError(f'the letter {entry["letter"]} is used twice')
                        result['hand'][{'section': 'sections', 'detail': 'details', 'auxiliary': 'auxiliary', 'broken': 'broken'}[kind]].append(entry)
                    except DrawingError as exc:
                        problems.append(f'line {line}: {exc}')
                    continue
                if kind in PLANNED_VIEWS:
                    warnings.append(f'line {line}: {kind} views: {PLANNED_VIEWS[kind]}' if kind in ('section', 'detail')
                                else f'line {line}: {kind} views are planned ({PLANNED_VIEWS[kind]}) and are not drawn yet')
                    continue
                try:
                    if kind != 'view' or len(tokens) < 3:
                        raise DrawingError('a view is written: view V1 front;  (directions: ' + ', '.join(DIRECTIONS) + ')')
                    view = {'id': tokens[1], 'direction': tokens[2], 'line': line}
                    if not re.fullmatch(r'[A-Za-z_]\w*', view['id']):
                        raise DrawingError(f'view name {view["id"]!r} must be a word such as V1')
                    if view['id'] in seen:
                        raise DrawingError(f'view {view["id"]} is declared twice')
                    if view['direction'] not in DIRECTIONS:
                        raise DrawingError(f'unknown view direction {view["direction"]!r} (use {", ".join(DIRECTIONS)})')
                    rest = tokens[3:]
                    while rest:
                        word = rest.pop(0)
                        if word == 'of':
                            target = rest.pop(0) if rest else ''
                            if target != 'subject':
                                raise DrawingError('a view is of the subject (view V1 front of subject)')
                        elif word == 'projectedFrom':
                            view['parent'] = rest.pop(0) if rest else ''
                        elif word == 'scale':
                            view['scale'] = _scale(rest.pop(0) if rest else '')
                        elif word == 'at':
                            view['at'] = _point(rest.pop(0) if rest else '')
                        elif word == 'hidden':
                            view['hidden'] = _flag(rest.pop(0) if rest else '')
                        elif word == 'label':
                            view['label'] = _unquote(rest.pop(0) if rest else '')
                        else:
                            raise DrawingError(f'unknown view option {word!r} (of, projectedFrom, scale, at, hidden, label)')
                    if view['direction'] == 'exploded' and any(v['direction'] in ('iso', 'exploded') for v in views):
                        raise DrawingError('a sheet has one pictorial view: iso or exploded (make a second drawing for the other)')
                    if view['direction'] == 'iso' and any(v['direction'] == 'exploded' for v in views):
                        raise DrawingError('a sheet has one pictorial view: iso or exploded (make a second drawing for the other)')
                    if view.get('scale') and view['direction'] not in ('iso', 'exploded'):
                        warnings.append(f'line {line}: view {view["id"]} keeps the sheet scale; only an isometric view may '
                                        'have its own scale, since projected views must line up')
                        view.pop('scale')
                    seen.add(view['id'])
                    views.append(view)
                except DrawingError as exc:
                    problems.append(f'line {line}: {exc}')
            for view in views:
                parent = view.get('parent')
                if parent and parent not in seen:
                    problems.append(f'line {view["line"]}: view {view["id"]} is projected from {parent}, which is not declared')
            directions = [v['direction'] for v in views]
            for direction in set(directions):
                if directions.count(direction) > 1:
                    problems.append(f'two views look from {direction}; each direction can be drawn once')
            if views:
                if 'front' not in directions:
                    problems.append('the views need a front view: the other views are placed around it')
                result['views'] = views
        elif name == 'notes':
            for line, row in each(block):
                tokens = _tokens(row)
                if tokens[:1] == ['note'] and len(tokens) == 2 and tokens[1].startswith('"'):
                    result['notes'].append(_unquote(tokens[1]))
                else:
                    problems.append(f'line {line}: a note is written: note "Remove all burrs.";')
        elif name == 'annotations':
            for line, row in each(block):
                tokens = _tokens(row)
                if tokens[:1] == ['dimensions']:
                    if len(tokens) != 2 or tokens[1] not in DIMENSION_MODES:
                        problems.append(f'line {line}: dimensions is auto, overall or none')
                    else:
                        result['dimensions'] = tokens[1]
                elif tokens[:1] == ['dimension']:
                    # dimension D1 between Part.bottom and Part.top;  (named faces: MT_DRAWINGS.md 5.3)
                    if len(tokens) != 6 or tokens[2] != 'between' or tokens[4] != 'and' or not re.fullmatch(r'[A-Za-z_]\w*', tokens[1]):
                        problems.append(f'line {line}: a dimension between faces is written: dimension D1 between Part.bottom and Part.top;')
                    elif any(not re.fullmatch(r'[A-Za-z_][\w\-]*(?:\.[A-Za-z_]\w*)+(?:\.\d+)?', t) for t in (tokens[3], tokens[5])):
                        problems.append(f'line {line}: a face is named part.role (or part.role.2): Part.bottom, Part.bore.1')
                    elif any(r['id'] == tokens[1] for r in result['references']):
                        problems.append(f'line {line}: dimension {tokens[1]} is declared twice')
                    else:
                        result['references'].append({'id': tokens[1], 'a': tokens[3], 'b': tokens[5], 'line': line})
                elif tokens[:1] == ['interfaces']:
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off'):
                        problems.append(f'line {line}: interfaces is on or off')
                    else:
                        result['interfaces'] = tokens[1] == 'on'
                elif tokens[:1] == ['geometry']:      # a weldment's centre lines, lengths and angles (auto: on for weldments)
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off', 'auto'):
                        problems.append(f'line {line}: geometry is on, off or auto')
                    else:
                        result['geometry'] = {'on': True, 'off': False, 'auto': 'auto'}[tokens[1]]
                elif tokens[:1] == ['sequence']:      # the assembly sequence table (components in build order, joints, screws)
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off'):
                        problems.append(f'line {line}: sequence is on or off')
                    else:
                        result['sequence'] = tokens[1] == 'on'
                elif tokens[:1] == ['inspection']:      # a number beside every size, for the measuring room (drawing_inspection.py)
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off'):
                        problems.append(f'line {line}: inspection is on or off')
                    else:
                        result['inspection'] = tokens[1] == 'on'
                elif tokens[:1] == ['welds']:
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off'):
                        problems.append(f'line {line}: welds is on or off')
                    else:
                        result['welds'] = tokens[1] == 'on'
                elif tokens[:1] == ['bom']:
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off', 'parts', 'components'):
                        problems.append(f'line {line}: bom is on, off, parts or components')
                    else:   # components: one line per component of an assembly (its outputs), identical ones counted
                        result['bom'] = 'components' if tokens[1] == 'components' else tokens[1] in ('on', 'parts')
                elif tokens[:1] == ['ordinates']:
                    if len(tokens) != 2 or tokens[1] not in ('on', 'off'):
                        problems.append(f'line {line}: ordinates is on or off')
                    else:
                        result['ordinates'] = tokens[1] == 'on'
                elif tokens[:1] and tokens[0] in HAND_KINDS:
                    try:
                        result.setdefault('placed', []).append({**read_hand(tokens, _length3, _length_mm), 'line': line})
                    except ValueError as exc:
                        if 'on' in tokens[1:3]:      # the older planned form (dim D1 on V1 subject.width): accepted and not drawn, as it always was
                            warnings.append(f'line {line}: hand-placed {tokens[0]} annotations are planned in this form and not drawn; {exc}')
                        else:
                            problems.append(f'line {line}: {exc}')
                elif tokens[:1] and tokens[0] in PLANNED_ANNOTATIONS:
                    warnings.append(f'line {line}: hand-placed {tokens[0]} annotations are planned (with Bake); '
                                    'the sheet is dimensioned automatically for now')
                else:
                    problems.append(f'line {line}: an annotation is written: dimensions auto;  (or overall, none), ordinates on; or dimension D1 between Part.bottom and Part.top;')
        elif name in PLANNED_BLOCKS:
            if block['body'].strip():
                warnings.append(f'line {_line(source, block["start"])}: the {name} block is planned ({PLANNED_BLOCKS[name]}) '
                                'and is not drawn yet')
        else:
            warnings.append(f'line {_line(source, block["start"])}: block {name!r} is not part of a drawing and is ignored')
    if 'descriptor' in names and not is_drawing(source) and not any('profile draw' in p or 'kind Drawing' in p for p in problems):
        problems.append('line 1: the descriptor must say role Document; profile draw;')
    if not result['subject'] and not any('about' in p for p in problems):
        problems.append('line 1: a drawing names its model: about { object Project.Model; level type; }')
    return result


def class_name(subject_path):
    """The MT class name of a library model path: 'User Library/CadTools/Bracket.mt' -> 'CadTools.Bracket'
    (the same rule as mt_descriptor.qualified_name)."""
    return '.'.join(class_parts(Path(subject_path).with_suffix('').parts))


def resolve_subject(root, subject, drawing_path=None):
    """The library-relative path of the subject model, from its class name such as CadTools.SheetMetalBracketDemo
    (a library path is accepted too, for tools that pass one)."""
    root = Path(root).resolve()
    candidates = []
    if subject.endswith('.mt'):
        candidates.append(root / subject)
        if drawing_path:
            candidates.append((root / drawing_path).parent / subject)
    for path in candidates:
        path = path.resolve()
        if path.is_file() and path.is_relative_to(root):
            return path.relative_to(root).as_posix()
    if not subject.endswith('.mt'):
        from mtstudio.language.mt_descriptor import qualified_name
        for prefix in ('User Library', 'Standard Library'):
            for path in sorted((root / prefix).rglob(subject.split('.')[-1] + '.mt')):
                if qualified_name(root, path) == subject:
                    return path.relative_to(root).as_posix()
    raise DrawingError(f'The subject {subject!r} was not found in the library')


def piping_drawing_source(subject_path, line, name, today=None, projection=None, standard=None):
    """The source of a drawing of one pipe line of `subject_path`: its piping isometric."""
    quote_text = lambda text: json.dumps(str(text), ensure_ascii=False)
    source = new_drawing_source(subject_path, name=name, today=today, assembly=True, projection=projection, standard=standard)
    ident = re.sub(r'[^A-Za-z0-9]+', '-', f'{Path(subject_path).stem} {line}').strip('-').upper()
    source = re.sub(r'id "[^"]*"; title "[^"]*";', lambda _: f'id {quote_text(ident)}; title {quote_text(line)};', source, count=1)
    source = source.replace(' documentType "Assembly drawing";', ' documentType "Piping isometric";')
    source = re.sub(r'summary "[^"]*";', lambda _: f'summary {quote_text(f"Piping isometric of line {line} of {Path(subject_path).stem}.")};', source, count=1)
    source = re.sub(r'  views \{.*?\}\n  annotations \{.*?\}\n', lambda _: f'  views {{ piping {quote_text(line)}; }}\n', source, flags=re.S)
    return re.sub(r'  notes \{.*?\}\n', '', source, flags=re.S)


def fabrication_drawing_source(subject_path, name=None, today=None, assembly=False, general=None, projection=None, standard=None):
    """The source of a fabrication drawing of `subject_path`: a landscape sheet (as large as its tables need) with the standard views and the overall sizes, the
    bill of materials with its balloons, the welds, the frame cut list and a flat pattern with its bend table for each sheet part. It is the
    Fabrication sheet as a drawing (Production audit PRD-042): one that can be edited, revised and released like any other."""
    stem = Path(subject_path).stem
    source = new_drawing_source(subject_path, name=name or f'{stem}Fabrication', today=today, assembly=assembly, general=general,
                                projection=projection, standard=standard)
    source = source.replace(' approvedBy "";', ' approvedBy ""; documentType "Fabrication drawing";', 1).replace(' documentType "Assembly drawing"; documentType', ' documentType', 1)
    source = re.sub(r'summary "[^"]*";', lambda _: f'summary {json.dumps(f"Fabrication drawing of {stem}: views, parts list, welds, cut list and flat patterns.")};', source, count=1)
    source = source.replace('sheet { size auto;', 'sheet { size auto; orientation landscape;', 1)      # A3 or larger: the cut list and bend tables fit
    views = '  views { view V1 front; view V2 top; view V3 left; view V4 iso; flat auto; }\n  annotations { dimensions overall; bom parts; welds on; }\n'
    return re.sub(r'  views \{.*?\}\n(  annotations \{.*?\}\n)?', lambda _: views, source, count=1, flags=re.S)


def new_drawing_source(subject_path, name=None, today=None, assembly=False, general=None, projection=None, standard=None):
    """The source of a new drawing of `subject_path` (a library-relative path), with the standard views. An assembly gets a general
    assembly drawing instead: its document type says so, the views are the side elevation and an isometric without hidden lines, and
    the sizes are the overall ones (the bill of materials and its balloons carry the rest; RoadBike drawings)."""
    import datetime
    standard = standard or 'ISO'
    projection = projection or ('third' if standard == 'ASME' else 'first')
    stem = Path(subject_path).stem
    name = name or f'{stem}Drawing'
    ident = re.sub(r'[^A-Za-z0-9]+', '-', stem).strip('-').upper()
    today = today or datetime.date.today().isoformat()
    kind = 'Assembly' if assembly else 'Detail'
    views = ('  views { view V1 front; view V4 iso; sections none; details none; }\n  annotations { dimensions overall; bom components; }\n' if assembly
             else '  views { view V1 front; view V2 top; view V3 left; view V4 iso; }\n')
    return (f'MT {name} {{\n'
            f'  descriptor {{\n'
            f'    role Document; profile draw; genre description;\n'
            f'    id "{ident}"; title "{stem}"; revision A; status draft; date "{today}";\n'
            f'    drawnBy ""; approvedBy "";' + (' documentType "Assembly drawing";' if assembly else '') + '\n'
            f'  }}\n'
            f'  about {{ summary "{kind} drawing of {stem}."; object {class_name(subject_path)}; level type; }}\n'
            f'  sheet {{ size auto; standard {standard}; projection {projection}; scale auto; template TitleBlock.{"ASME" if standard == "ASME" else "ISO7200"}; units mm; '
            f'generalTolerance "ISO 2768-{general or "m"}"; hidden {"off" if assembly else "on"}; }}\n'
            f'  part {{ material from subject; mass from subject; }}\n'
            + views +
            f'  notes {{ note "Remove all burrs and break sharp edges."; }}\n'
            f'}}\n')
