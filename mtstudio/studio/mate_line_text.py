"""Mate lines as text (language/mt_mate_lines): a line written again with one value changed, a line turned into its long form, and a mate of the long
form written as a line.

    edit(source, name, bindings)      the line with those inputs changed, or None when a line cannot say it
    long_form(source, names)          the lines as `module` statements
    as_line(root, path, source, name) a module mate as a line, kept only when the part it moves ends in the same place
    write_lines(root, source, params) the command "Write the mates as lines", for a whole file"""
from __future__ import annotations

import re
from pathlib import Path

JOINTS = 'Geometry.Joints.'
CONSTRAIN = JOINTS + 'Constrain'
WORD = {JOINTS + 'RigidJoint': 'fix', JOINTS + 'RevoluteJoint': 'hinge', JOINTS + 'SliderJoint': 'slide', CONSTRAIN: 'mate', 'Geometry.Assembly.MateSolid': 'fix'}
VALUES = {'fix': {'angle': 'turn', 'offset': 'by'}, 'hinge': {'angle': 'turn', 'angleMin': 'from', 'angleMax': 'to'},
          'slide': {'offset': 'by', 'offsetMin': 'from', 'offsetMax': 'to'}, 'mate': {'distance': 'by', 'angle': 'at'}}
ORDER = ('turn', 'by', 'from', 'to')
HOW = {'coincident': 'on', 'distance': 'on', 'concentric': 'in', 'flush': 'flush with', 'tangent': 'tangent to', 'parallel': 'parallel to', 'perpendicular': 'square to',
       'angle': 'at'}
# what an input that a line does not name must be for the line to mean the same
QUIET = {'relation': ('coincident',), 'axisEnds': ('flip', 'picks'), 'lockTurn': ('false',), 'solids': ('[]',), 'parents': ('[]',), 'start': ('[]',), 'more': ('[]',),
         'fromFrame': ('part', 'world'), 'toFrame': ('parent', 'world'), 'maxDistance': ('0 mm', '0 m'), 'maxAngle': ('180 deg',),
         'fromNx': ('0',), 'fromNy': ('0',), 'fromNz': ('1',), 'toNx': ('0',), 'toNy': ('0',), 'toNz': ('1',)}
READS = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*(?:\[\s*(\d+)\s*\])?\s*$')
FACE = re.compile(r'^\s*Face\(\s*"([^"]+)"\s*(?:,\s*(.*\S)\s*)?\)\s*$')
ROUND = re.compile(r'(?:^|\.)(?:round|wall)$')
JOINED = re.compile(r'^Geometry\.(?:Joints\.(?!JointOrigin$)|Assembly\.MateSolids?$)')
NOTHING = re.compile(r'^[-+]?0(?:\.0*)?\s*[a-z]*$')
SAME = 1e-6      # metres
COUNTED = re.compile(r'^(?:constrain|rigid_joint|revolute_joint|slider_joint|mate_solid|mate|hinge|slide|fix)_?\d*$')


def _sc():
    from mtstudio.studio import studio_commands
    return studio_commands


def is_line(row) -> bool:
    return bool(row and row.get('mate_line'))


def lines_of(source: str) -> dict:
    return {name: row for name, row in _sc()._rows(source).items() if is_line(row)}


# ---------------------------------------------------------------- writing a line
def pieces(source: str, row: dict) -> dict:
    """A line's parts as texts."""
    said = row['mate_line']

    def face(item):
        return source[slice(*item['span'])] + (f" near {source[slice(*item['near_span'])]}" if item['near'] else '')
    return {'word': said['word'], 'how': said['how'], 'a': face(said['a']), 'b': face(said['b']), 'along': face(said['along']) if said['along'] else None,
            'values': {word: source[slice(*span)].strip() for word, (_, span) in said['values'].items()}, 'flipped': said['flipped'],
            'name': row['id'] if said.get('named') else None}


def written(said: dict) -> str:
    values = said['values']
    how = f"at {values['at']} to" if said['how'] == 'at' else said['how']
    parts = [said['word'], said['a'], how, said['b']]
    if said['along']:
        parts.append('along ' + said['along'])
    parts += [f'{word} {values[word]}' for word in ORDER if values.get(word) not in (None, '')]
    parts += ['flipped'] if said['flipped'] else []
    parts += ['as ' + said['name']] if said['name'] else []
    return ' '.join(parts) + ';'


def _plain(text) -> str:
    return re.sub(r'\s+', ' ', str(text if text is not None else '')).strip().strip('"')


def _turned(said: dict) -> bool:
    """Whether the long form's `flip` is true when the line does not say flipped."""
    return said['word'] != 'mate' and said['how'] == 'on'


def changed_pieces(said: dict, texts: dict, bindings: dict) -> dict | None:
    """The pieces with these inputs of the long form changed (None: taken away), or None when the line has no words for one of them."""
    said = {**said, 'values': dict(said['values'])}
    values = VALUES[said['word']]
    for port, text in bindings.items():
        if text is not None and _plain(text) == _plain(texts.get(port)):
            continue
        if port in values and port != 'angle' or port == 'angle' and said['word'] != 'mate':
            if text is None:
                said['values'].pop(values[port], None)
            else:
                said['values'][values[port]] = str(text).strip()
        elif port == 'angle':
            if said['how'] == 'at' or _plain(bindings.get('kind')) == 'angle':
                said['values']['at'] = str(text or '0 deg').strip()
            elif not (text is None or NOTHING.match(_plain(text))):
                return None
        elif port == 'flip':
            if text is not None and _plain(text) not in ('true', 'false'):
                return None
            said['flipped'] = (_plain(text) == 'true') != _turned(said)
        elif port == 'kind' and said['word'] == 'mate':
            kind = _plain(text) or 'coincident'
            if kind not in HOW:
                return None
            said['how'] = HOW[kind]
            if kind == 'coincident' and 'distance' not in bindings:
                said['values'].pop('by', None)
            if kind == 'distance' and 'distance' not in bindings:
                said['values'].setdefault('by', '0 mm')
            if kind == 'angle' and 'angle' not in bindings:
                said['values'].setdefault('at', '0 deg')
        elif text is None or _plain(text) in QUIET.get(port, ()) or port in ('fromEntity', 'toEntity') and _plain(text) == 'face':
            continue
        else:
            return None
    if said['how'] != 'at':
        said['values'].pop('at', None)
    if said['word'] == 'mate' and said['how'] != 'on':
        by = said['values'].pop('by', None)
        if by and not NOTHING.match(by) and 'distance' in bindings:
            return None
    return said


def _with_line(source: str, row: dict, text: str) -> str:
    return _sc()._apply(source, [(*row['span'], text)])


def edit(source: str, name: str, bindings: dict) -> str | None:
    row = _sc()._row(source, name)
    said = changed_pieces(pieces(source, row), row['binding_texts'], bindings)
    return None if said is None else _with_line(source, row, written(said))


def named(source: str, name: str, new: str) -> str:
    """The line with `as new`."""
    row = _sc()._row(source, name)
    return _with_line(source, row, written({**pieces(source, row), 'name': new}))


def keep_names(before: str, after: str, gone: str = '') -> str:
    """A line without `as` is called by its part and its word, the second one with a 2: when one of them goes, the others keep the name they had."""
    was = {}
    for name, row in lines_of(before).items():
        was.setdefault(before[slice(*row['span'])], []).append(name)
    was = {text: [name for name in names if name != gone] for text, names in was.items()}
    for _ in range(len(was) + 1):
        for name, row in lines_of(after).items():
            names = was.get(after[slice(*row['span'])]) or []
            if not names or name in names:
                continue
            taken = set(_sc()._rows(after)) - {name}
            wanted = next((one for one in names if one not in taken), None)
            if wanted:
                after = named(after, name, wanted)
                break
        else:
            return after
    return after


# ---------------------------------------------------------------- a line as a module
def _ring_of(source: str, name: str) -> list:
    from mtstudio.language import mt_mate_lines
    rows = list(lines_of(source).values())
    chain = {}
    for row in rows:
        chain.setdefault(row['mate_line']['part'][0], []).append(row)
    return next((ring for ring in mt_mate_lines._rings(rows, chain) if _sc()._row(source, name)['mate_line']['part'][0] in ring), [])


def _reread(source: str, old: tuple, new: str, keep) -> str:
    """`source` with everything that reads the part `old` (name, port, whether a list) reading the module `new`, but for the statements in `keep`."""
    sc = _sc()
    part, port, many = old
    rows, quiet = sc._rows(source), sc.mask(source)
    held = [span for name in keep for span in sc._ranges(source, rows[name])]
    inside = lambda at: any(start <= at < end for start, end in held)
    edits = []
    for match in re.finditer(rf'(?<![\w.])((?:steps|algorithm)\.)?{re.escape(part)}\.{re.escape(port)}\b', quiet):
        if not inside(match.start()) and not any(is_line(row) and row['span'][0] <= match.start() < row['span'][1] for row in rows.values()):
            edits.append((match.start(), match.end(), f"{match.group(1) or ''}{new}.{'solids' if many else 'solid'}"))
    for name, row in rows.items():      # the faces of the lines: their part is now the module
        if is_line(row) and name not in keep:
            for face in (row['mate_line']['a'], row['mate_line']['b'], row['mate_line']['along']):
                if face and face['part'] == part and face['path']:
                    start = face['span'][0]
                    text = source[slice(*face['span'])]
                    rest = text[len(part):]
                    if re.match(rf'\.{re.escape(port)}\b', rest):
                        rest = rest[len(port) + 1:]
                    edits.append((start, face['span'][1], new + ('.solids' if many else '') + rest))
    return sc._apply(source, edits)


def long_form(source: str, names) -> str:
    """Each of these lines as its `module` statement. The module moves the part where its other lines put it, and whatever read the part reads the
    module."""
    sc = _sc()
    rows = sc._rows(source)
    for name in sorted(names, key=lambda key: rows[key]['span'][0] if key in rows else 0, reverse=True):      # the last line first, so each module reads the one above it
        row = sc._row(source, name)
        if not is_line(row):
            continue
        ring = _ring_of(source, name)
        if ring:
            raise ValueError(f"{name} is one of the lines that hold {', '.join(ring)} together in a ring, which the long form cannot do: change the line itself")
        part = tuple(row['mate_line']['part'])
        mine = [key for key, other in lines_of(source).items() if other['mate_line']['part'][0] == part[0]]
        indent = sc._line_start(source, row['span'][0])
        extra = sc._binding_extra(source, sc._rows(source))
        text = '\n'.join([f"module {row['class']} {name};"] + [f'{indent}{extra}{name}.{port} = {value};' for port, value in row['binding_texts'].items()])
        marked = sc._apply(source, [(*row['span'], text)])
        keep = [key for key in mine if key in sc._rows(marked)] + [name]
        source = _reread(marked, part, name, [*dict.fromkeys(keep), part[0]])
    return source


def on_parts(source: str, bindings: dict) -> dict:
    """Inputs that read a mate line's result (`m1.solid`, as a click on the moved body gives it) read the part instead (`block.solid`): in a file
    with lines that is the part where all its lines put it, and it stays the one name the part is shown and mated by."""
    lines = lines_of(source)
    if not lines:
        return bindings

    def part(match):
        row = lines.get(match[1])
        if not row:
            return match[0]
        name, port, many = row['mate_line']['part']
        return f'{name}.{port}' if (match[2] == 'solids') == bool(many) else match[0]
    quiet = lambda text: re.sub(r'"[^"\n]*"|(?<![\w.])(\w+)\.(solids|solid)\b', lambda found: part(found) if found[1] else found[0], text)
    return {port: quiet(text) if isinstance(text, str) else [quiet(item) if isinstance(item, str) else item for item in text] if isinstance(text, list) else text
            for port, text in bindings.items()}


# ---------------------------------------------------------------- a module as a line
def _own_point(built, pick, own: bool):
    """A pick's point in the part's own coordinates, as a line writes it."""
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.kernel.named_faces import own_shape
    point = gp_Pnt(*pick)
    if own:
        point = point.Transformed(moves_of(built)[0])
    point = point.Transformed(own_shape(built)[1].Inverted())
    return [point.X(), point.Y(), point.Z()]


def face_text(built, point, edge: bool = False, round_: bool = False) -> list[str]:
    """The shortest name of the face (or edge) of a built part nearest a point of its own frame, with the same and `near` after it, or [] when no
    name is certain. round_: a click on a rim stands for the round face it ends."""
    from mtstudio.kernel import named_faces as nf
    from mtstudio.kernel.geometry_joint_options import _edges_of
    from mtstudio.kernel.geometry_mechanism import _nearest
    rows = nf.rows_of(built)
    if not rows:
        return []
    far = [_nearest(None, [row['face']], point)[1] for row in rows]
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.mate_notes import FAR, _size
    if min(far) > FAR * _size(shape_of(built)):      # not a click on this part: the long form says how far off it is
        return []
    touching = [row for row, gap in zip(rows, far) if gap < 1e-6] or [rows[far.index(min(far))]]
    near = 'near (' + ', '.join(f'{round(value * 1000, 4) + 0.0:g} mm' for value in point) + ')'
    if edge and not round_:
        for a in touching:
            for b in touching:
                if a is b or a['kind'] != 'flat' or b['kind'] != 'flat' or not a['steps'] or not any(one.IsSame(two) for one in _edges_of(a['face']) for two in _edges_of(b['face'])):
                    continue
                for words in ([], list(a['steps'][0][:1])):
                    name = '.'.join([*words, f"edge({a['role']}, {b['role']})"])
                    try:
                        found = nf.find(built, name)
                    except ValueError:
                        continue
                    if found and _nearest(None, [a['face']], point)[1] < 1e-6:
                        return [name, f'{name} {near}']
        return []
    if round_:
        touching = [row for row in touching if row['kind'] in ('round', 'wall')]
    if not touching or (edge and not round_):
        return []
    row = touching[0]
    steps = row['steps'][0] if row['steps'] else ()
    tries = [[row['role']]] if not steps else [list(steps[:1]), [*steps[:1], row['role']], list(steps[:2]), [*steps[:2], row['role']]]
    for words in tries:
        fits = nf._matching(rows, tuple(words))
        if row in fits and nf._one_surface(fits):
            name = '.'.join(words)
            return [name, f'{name} {near}']
    for words in tries[::-1]:
        if row in nf._matching(rows, tuple(words)):
            return ['.'.join(words) + ' ' + near]
    return []


def _pick(text):
    from mtstudio.studio.pick_names import _in_metres
    if not str(text or '').strip().startswith('Pick('):
        return None
    read = _in_metres(str(text))
    return read and (read[0][:3], read[1].strip(' ,"'))


def _operand(source: str, body: str, listed: str | None):
    """The part a line names for `pin.solid` or `gear.parts[2]`, or None."""
    from mtstudio.language import mt_mate_lines
    found = READS.match(body or '')
    if not found or listed and not re.fullmatch(rf'\s*{re.escape(found[1])}\.\w+\s*', listed):
        return None
    part, port, index = found.groups()
    ports = mt_mate_lines.ports_of(source, {name: row['class'] for name, row in _sc()._rows(source).items() if not is_line(row)})
    guessed = mt_mate_lines._port({'part': part, 'path': []}, ports)
    return (part if guessed[0] == port and guessed[1] == (index is not None) else f'{part}.{port}') if index is not None or port == guessed[0] or port == 'solid' else f'{part}.{port}'


def _drawn(root, path, source, body):
    """The body's corners where the file puts it."""
    from mtstudio.studio.joint_frames import solid_build
    found = READS.match(body)
    rows, _ = solid_build(root, path, source, f'{found[1]}.{found[2]}' if found[3] else body, every=bool(found[3]))
    return (rows if isinstance(rows, list) else [rows]) if rows else None


def _alike(one, other) -> bool:
    import numpy
    if not one or not other or len(one) != len(other):
        return False
    for a, b in zip(one, other):
        a, b = (item.get('vertices') or item.get('bounds') or [] for item in (a, b))
        a, b = (numpy.asarray(side, float).reshape(-1) for side in (a, b))
        if a.shape != b.shape or not a.size or float(numpy.max(numpy.abs(a - b))) > SAME:
            return False
    return True


def _as_text(source: str, name: str, texts: dict, line: str, body: str, listed: str | None) -> str:
    """The file with the module `name` written as `line`, and what read its result reading the part."""
    sc = _sc()
    row = sc._row(source, name)
    ranges = sc._ranges(source, row)
    quiet = sc.mask(source)
    part = READS.match(body)
    plain = f'{part[1]}.{part[2]}'
    inside = lambda at: any(start <= at < end for start, end in ranges)
    edits = [(ranges[0][0], ranges[0][1], line)] + [(*sc._line_cut(source, start, end), '') for start, end in ranges[1:]]
    for match in re.finditer(rf'(?<![\w.])((?:steps|algorithm)\.)?{re.escape(name)}\.(solids?)\b', quiet):
        if not inside(match.start()):
            whole = listed or plain if match[2] == 'solids' else body
            edits.append((match.start(), match.end(), (match[1] or '') + whole))
    for key, other in sc._rows(source).items():      # lines that named the module as the part
        if is_line(other):
            for face in (other['mate_line']['a'], other['mate_line']['b'], other['mate_line']['along']):
                if face and face['part'] == name and face['path']:
                    start = face['span'][0]
                    edits.append((start, start + len(name), part[1]))
    return sc._apply(source, edits)


def _values_said(word: str, kind: str, texts: dict, also=()) -> dict | None:
    """The values of the long form as the line's words, or None when the mate says something more."""
    values = {}
    for port, say in VALUES[word].items():
        if port in texts and not (word == 'fix' and NOTHING.match(texts[port])) and not (word == 'mate' and (port == 'angle') != (kind == 'angle')):
            values[say] = texts[port]
    if word == 'mate' and kind != 'distance':
        values.pop('by', None)
    elif word == 'mate':
        values.setdefault('by', '0 mm')
    if kind == 'angle' and word == 'mate':
        values.setdefault('at', '0 deg')
    rest = {port: text for port, text in texts.items() if port not in ('solid', 'solids', 'parent', 'fromPoint', 'toPoint', 'kind', 'flip', 'fromEntity', 'toEntity', *VALUES[word], *also)}
    if any(_plain(text) not in QUIET.get(port, ()) for port, text in rest.items() if not port.endswith(('Nx', 'Ny', 'Nz'))):
        return None
    return values


def _name_said(part: str, word: str, name: str) -> str | None:
    return None if name == f'{part}_{word}' or COUNTED.match(name) else name      # constrain_1 is only a count: a line is called by its part


def _refused(root, path, source) -> bool:
    """Whether the file says something is wrong when it is built: a part is drawn where it was when its line is refused, so the drawing does not tell."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    return bool(result.get('evaluation_error') or result.get('compilation_error'))


def _worded(root, path, source, name, texts, word, how, a, b, faces, solid, part, told='') -> str | None:
    """The line of a mate whose faces are named (a line that was written out, or one by hand): the same words, so nothing is built, but for
    a joint whose faces do not say whether they are flat or round."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    values = _values_said(word, _plain(texts.get('kind')) or 'coincident', texts, ('along',))
    if values is None:
        return None
    said = [f'{head}.{face[1]}' + (f' near ({face[2]})' if face[2] else '') for head, face in zip((a, b), faces)]
    along = texts.get('along')
    if along:
        way, edge = re.sub(r'\s', '', along), FACE.match(along)
        along = next((axis for axis, numbers in (('x', '1,0,0'), ('y', '0,1,0'), ('z', '0,0,1')) if way == f'Pick(0,0,0,{numbers})'), None) or (edge and f'{b}.{edge[1]}' + (f' near ({edge[2]})' if edge[2] else ''))
        if not along:
            return None
    flip = _plain(texts.get('flip')) == 'true'
    if word != 'mate':      # a joint does not say on or in, only which way round; its faces say it
        how = told or (None if not any(ROUND.search(face[1]) for face in faces) else 'in')
    for way in ([how] if how else ['on', 'in']):
        line = {'word': word, 'how': way, 'a': said[0], 'b': said[1], 'along': along, 'values': values, 'flipped': flip != (word != 'mate' and way == 'on'), 'name': _name_said(part[1], word, name)}
        changed = _as_text(source, name, texts, written(line), solid, texts.get('solids'))
        try:
            parse_descriptor(changed)
            if how is None and (not _drawn(root, path, changed, solid) or _refused(root, path, changed)):
                continue
        except ValueError:
            continue
        return changed
    return None


def as_line(root: Path, path: str, source: str, name: str, how: str = '') -> str | None:
    """The file with the mate `name` written as one line, or None when both faces cannot be named for certain, the mate has more to say than a line
    can, or the part would end up somewhere else. how: on or in, when the line it was is known (a file that does not build by itself cannot tell)."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    from mtstudio.studio.joint_frames import solid_build
    sc = _sc()
    row = sc._row(source, name)
    word = WORD.get(row['class'])
    if not word or is_line(row) or name in sc._repeated(source) or any(span[0] < row['span'][0] for span in row.get('binding_statement_spans', {}).values()):
        return None
    if not any(one is row or one.get('id') == name for one in parse_descriptor(source)['body'] if one['kind'] == 'module'):      # inside a loop or an if
        return None
    texts = {port: source[slice(*span)].strip() for port, span in row['binding_spans'].items()}
    if any(sc.mask(source)[start:end] != source[start:end] and '//' in source[start:end] for start, end in sc._ranges(source, row)):      # a comment inside it would be lost
        return None
    solid, parent = texts.get('solid', ''), texts.get('parent', '')
    if not solid and re.fullmatch(r'\w+\.\w+', texts.get('solids', '')):      # a Component is moved as its list of bodies alone
        solid = texts['solids'] + '[0]'
    if 'parents' in texts and READS.match(parent) and texts['parents'] == parent.partition('[')[0].strip():      # all the bodies of the part it names, as the line means it
        texts.pop('parents')
    a, b = _operand(source, solid, texts.get('solids')), _operand(source, parent, None)
    worded = [FACE.match(texts.get(port, '')) for port in ('fromPoint', 'toPoint')]      # its faces are named already: the line says the same words
    modules = sc._rows(source)
    if any(found and JOINED.match((modules.get(found[1]) or {}).get('class') or '') for found in (READS.match(solid), READS.match(parent))):      # held by another mate in the long form
        return None
    start, end = _pick(texts.get('fromPoint')), _pick(texts.get('toPoint'))
    if not a or not b or not all(worded) and (not start or not end) or a.split('.')[0] == b.split('.')[0]:
        return None
    part = READS.match(solid)
    readers = set(sc._references(source, part[1], sc._rows(source))) - {name, '(model output)'}
    if any(reader == '(other statement)' or not is_line(sc._rows(source)[reader]) for reader in readers):      # something else reads the part before this mate
        return None
    kind = _plain(texts.get('kind')) or 'coincident'
    told, how = how, (HOW.get(kind) if word == 'mate' else None) or ('on' if word != 'mate' else None)
    if how is None:
        return None
    if all(worded):
        whole, member = READS.match(texts.get('solids', '')), READS.match(solid)
        if a and whole and member and whole[2] == 'parts' != member[2] and whole[1] == member[1] and worded[0][1].startswith(member[2] + '.'):
            a = member[1]      # a face of one part of a sub-assembly, all of which is moved: `cover.lid.bottom`
        return _worded(root, path, source, name, texts, word, how, a, b, worded, solid, part, told)
    built = {}
    for key, body in (('a', solid), ('b', parent)):
        rows = _drawn(root, path, source, body)
        number = READS.match(body)[3]
        built[key] = rows[int(number or 0)] if rows and int(number or 0) < len(rows) else None
    if not all(built.values()):
        return None
    names, looks = {}, set()
    for key, pick, entity, frame, own in (('a', start, 'fromEntity', 'fromFrame', 'part'), ('b', end, 'toEntity', 'toFrame', 'parent')):
        what = _plain(texts.get(entity)) or ('face' if word == 'mate' else 'point')
        if pick[1].startswith('@'):
            names[key] = [pick[1][1:]]
            continue
        if what == 'point':
            return None
        point = _own_point(built[key], pick[0], _plain(texts.get(frame)) == own)
        rim = what == 'edge' and (word != 'mate' or kind == 'concentric')
        names[key] = face_text(built[key], point, what == 'edge', rim)
        if not names[key]:
            return None
        from mtstudio.kernel.named_faces import find
        found = find(built[key], names[key][0].partition(' near')[0], point)
        looks.add('round' if found and found['kind'] != 'plane' else 'flat')
    target = _drawn(root, path, source, f'{name}.solid')
    if not target:
        return None
    values = _values_said(word, kind, texts)
    if values is None:
        return None
    given = _name_said(part[1], word, name)
    flip = _plain(texts.get('flip')) == 'true'
    way = how if word == 'mate' else 'in' if 'round' in looks and 'flat' not in looks else 'on'
    tries = [(way, near, flipped) for near in ((0, 0), (0, 1), (1, 0), (1, 1)) for flipped in ((flip != (word != 'mate' and way == 'on')), (flip == (word != 'mate' and way == 'on')))]
    for way, near, flipped in tries:
        if any(number >= len(names[key]) for key, number in zip('ab', near)) or word == 'mate' and near != (0, 0):      # a mate is the same wherever on its faces it was clicked
            continue
        said = {'word': word, 'how': way, 'a': f"{a}.{names['a'][near[0]]}", 'b': f"{b}.{names['b'][near[1]]}", 'along': None,
                'values': values, 'flipped': flipped, 'name': given}
        try:
            changed = _as_text(source, name, texts, written(said), solid, texts.get('solids'))
            parse_descriptor(changed)
            there = _drawn(root, path, changed, solid)
        except ValueError:
            continue
        index = int(part[3] or 0)
        if there and _alike([there[index]] if len(there) > 1 else there, target):
            return changed
    return None


def write_lines(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """module.mate_lines: the mates of the file (or `name`) written as lines. A mate that cannot be one keeps its long form, and the whole file is built
    before and after: every body must stand where it stood."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    sc, path = _sc(), str(params.get('source_path') or '')
    wanted = [str(params['name'])] if params.get('name') else [name for name, row in sorted(sc._rows(source).items(), key=lambda item: item[1]['span'][0]) if WORD.get(row['class']) and not is_line(row)]
    if not wanted:
        raise ValueError('There is no mate in the long form here that a line could say')

    def bodies(text):
        result = authored_workspace(root, path, text)
        wire = (result.get('geometry') or {}).get('wireframe') or result.get('wireframe') or {}
        return {mesh['id']: mesh for mesh in wire.get('meshes') or []}, result.get('evaluation_error') or result.get('compilation_error')
    before, wrong = bodies(source)
    if wrong:
        raise ValueError(f'The file does not build as it is, so nothing can be compared: {wrong}')
    changed, done, left = source, [], []
    for name in wanted:
        text = as_line(root, path, changed, name)
        if text is not None:
            after, wrong = bodies(text)
            if wrong or after.keys() != before.keys() or not all(_alike([before[key]], [after[key]]) for key in before):
                text = None
        if text is None:
            left.append(name)
        else:
            changed = text
            done.append(name)
    if not done:
        raise ValueError(f"None of the mates could be written as a line with the same result: {', '.join(left)} stay as they are")
    return changed, f"Wrote {', '.join(done)} as lines" + (f"; {', '.join(left)} stay{'s' if len(left) == 1 else ''} in the long form" if left else ''), {'done': done, 'left': left}


# ---------------------------------------------------------------- what the commands call (studio_commands)
def insert_as_line(root: Path, path: str, source: str, name: str) -> tuple[str, str]:
    """(the file, the line's name) with a mate just put in by two clicks as one line, when that says the same; the file as it was and '' otherwise."""
    if not WORD.get((_sc()._rows(source).get(name) or {}).get('class')):
        return source, ''
    try:
        text = as_line(root, path, source, name)
    except (ValueError, KeyError, RuntimeError):      # a build that fails is told by the command, on the form the user made
        text = None
    return (source, '') if text is None else (text, next(iter(set(lines_of(text)) - set(lines_of(source))), name))


def add_line(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """A mate written as its line (`fix lid.bottom on box.top;`) put at the end of the algorithm: the form an agent or a person types."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    from mtstudio.language.mt_mate_lines import WORDS
    from mtstudio.studio.fixed_base import without_old_place
    sc = _sc()
    line = ' '.join(str(params.get('line') or '').split()).rstrip(' ;')
    if line.startswith('weld ') and not set(line) & set(';{}'):
        from mtstudio.studio.weld_line_text import add_weld
        return add_weld(root, source, line)
    if line.split(' ', 1)[0] not in WORDS or ';' in line or '{' in line or '}' in line:
        raise ValueError('Write one mate line, such as fix lid.bottom on box.top; It starts with ' + ', '.join(WORDS[:-1]) + f' or {WORDS[-1]}')
    before, section, rows = set(lines_of(source)), sc._algorithm(source), sc._rows(source)
    indent = sc._indent(source, rows)
    if sc._one_line(source, section):
        changed = sc._append_line(source, section, f'{line};', indent)
    else:
        at = section['end'] - 1
        while at > section['open'] + 1 and source[at - 1].isspace():
            at -= 1
        changed = source[:at] + f'\n{indent}{line};' + source[at:]
    parse_descriptor(changed)      # what is wrong with the line is said in its own words
    made = lines_of(changed)
    name = next(iter(set(made) - before), '')
    if not name:
        raise ValueError(f'This is not read as a mate: {line};')
    if line.startswith('fix '):      # where the part was set down says nothing once it is fixed to another one (GAP-067)
        changed = without_old_place(changed, name, made[name]['class'], {**made[name]['binding_texts'], 'fromFrame': '"part"'})
    return changed, f'Mated: {line};', {'name': name}


def edit_line(root: Path, source: str, params: dict, bindings: dict) -> tuple[str, bool]:
    """(source, True) with the line changed, or (source with the line in its long form, False) for an edit a line has no words for."""
    name = str(params['name'])
    given, path = dict(bindings), str(params.get('framePicks') or '')
    if path and any(str(given.get(port) or '').strip().startswith('Pick(') for port in ('fromPoint', 'toPoint')):
        changed = _new_faces(root, path, source, name, given)
        if changed is not None:
            return changed, True
    changed = edit(source, name, given)
    return (changed, True) if changed is not None else (long_form(source, [name]), False)


def _new_faces(root: Path, path: str, source: str, name: str, given: dict) -> str | None:
    """A line whose face was clicked again: put through the long form and back, so the new click is named and checked as a new mate's is."""
    from mtstudio.studio.studio_commands import edit_module
    try:
        changed = edit_module(root, long_form(source, [name]), {'name': name, 'bindings': given, 'framePicks': path})[0]
    except ValueError:
        return None
    return as_line(root, path, changed, name)


def renamed(source: str, old: str, new: str) -> str:
    """The line called `old` with `as new`; what reads it by name is changed by the rename itself."""
    return named(source, old, new)
