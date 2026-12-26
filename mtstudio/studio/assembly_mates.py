"""An assembly's parts and mates read one way, for every reader: the `assembly.mates` check, the `assembly.mates` command (the Chat and
outside agents) and the skills (skills/assembly-mating). ui/src/assemblyTree.js reads the Browser's rows the same way; keep the two alike.

    record(modules, source, facts) -> {
      'components': [{name, class, state, count, holds, placed_by}],   state: fixed | mated | in context | in hole | on layout | placed | free
      'mates':      [{name, class, part, parts, parent, target, target_ref, leaves, count}],
      'parts_list': [{part, class, count}],
      'base':       [names of the fixed components],
    }

`target` says how a mate's target frame is given, best first:
  named   a JointOrigin on the parent, joined by OriginJoint: the frame moves with its part
  part    a point the parent or another part gives (glass.lip, a Point output, an OriginPoint)
  pick    a face or edge picked on the parent (toEntity face / edge, Constrain, MateSet, MateFaces): fine, but a pick on a cylinder's
          seam snaps a straight edge, not the circle
  place   in place: the part stays where it is drawn and the joint is about a line (AsBuiltJoint, ScrewJoint ...)
  typed   coordinates written in the assembly (a PointXYZ of numbers): the mate repeats the parent's geometry and does not follow it
          (a mate with no parent only puts the base part in the world, so its typed target is not a finding)
"""
from __future__ import annotations

import re

GROUPING = 'Geometry.Assembly.Component'
FASTENERS = re.compile(r'^Geometry\.Hardware\.(FastenerPart|FastenerInHole|FastenersInHoles|IsoScrew|IsoHexBolt|IsoNut|IsoWasher|IsoFastenerStack|IsoFastenerSeries|'
                       r'IsoThreadedRod|StandardPart|TurnedFastener|TurnedFasteners|TurnedFastenersAt)$')
WELDS = re.compile(r'Weld(?!ment|ed)|WeldAtContact|Bead')
WELD_JOINT = 'Geometry.Joints.WeldJoint'      # weld tube to plate size 4 mm; (language/mt_weld_lines)
TURNS_OR_SLIDES = re.compile(r'^Geometry\.Joints\.(Revolute|Rotate|Slider|Cylindrical|Ball|Planar|PinSlot|Universal)Joint$')
MATE = re.compile(r'^Geometry\.(?:Assembly\.MateSolids?|Joints\.(?!JointOrigin$|JointPosition$|OriginPoint$|ContactSet$|MotionTrace$|MotionLink$)\w+)$')
GROUND = re.compile(r'^Geometry\.Joints\.Ground(?:Solid)?$')
IN_PLACE = re.compile(r'^Geometry\.(?:Joints\.(AsBuiltJoint|ScrewJoint|CamFollower|GearCoupling|RackPinion)|Joints\.RotateJoint)$')
PICKED = re.compile(r'^Geometry\.(?:Joints\.(Constrain|MateSet|MateFaces)|Assembly\.MateSolids?)$')
PLACEMENT = re.compile(r'^Geometry\.Operations\.(TranslateSolid|RotateSolid|PlaceSolids?|MoveCopy|MoveSolid|TransformSolid|PositionSolid)\w*$')
NAME = re.compile(r'(?<![.\w"])([A-Za-z_]\w*)(?=\s*(?:\.|\[|,|\]|$|\s))')
LOOP = re.compile(r'\bfor\s+each\s+\w+\s+in\s+range\(\s*(\d+)\s*\)\s*\{')
READS = re.compile(r'^\s*([A-Za-z_]\w*)\.[A-Za-z_]\w*\s*$')
# a part's position input: x, cz, x1, headX, topZ, x0, deckX0 ... (a layout value it is drawn at)
POSITION = re.compile(r'^(?:[xyz]\d?|c[xyz]|[a-z][a-z0-9]*[XYZ]\d?|[a-z][xyz])$')


def reads_from(text) -> str | None:
    """`name.port` -> name."""
    found = READS.match(str(text or ''))
    return found.group(1) if found else None


def part_name(cls: str) -> str:
    """A part's name in a list: its file, and the configuration put in (`Cfg.Variant_4c6f6e67` is "Cfg · Long"), as moduleCommands.shortClass in the app."""
    base, _, code = str(cls or '').partition('.Variant_')
    name = base.rsplit('.', 1)[-1]
    try:
        return f"{name} · {bytes.fromhex(code).decode('utf-8')}" if code else name
    except ValueError:
        return name


def list_key(module: dict) -> tuple[str, str]:
    """(class, name) of a part's line in the parts list. A part grouped from bodies (Component) has no file: its line is the name it was given,
    so a base and a cover are two lines and not 'Component x2'. The same rule as assemblyTree.js listName."""
    cls = module['class']
    if cls != GROUPING:
        return cls, part_name(cls)
    given = re.fullmatch(r'\s*"([^"]+)"\s*', str((module.get('bindings') or {}).get('name') or ''))
    return cls, given.group(1) if given else module['name']


COPIES = re.compile(r'^Geometry\.Assembly\.Component(?:Pattern|Mirror)$')


def copies_made(module: dict) -> tuple[int, bool]:
    """(how many copies of its part a Component pattern or mirror makes, whether there may be more): the holes a pattern fills are counted in the
    build, not in the text."""
    if not module['class'].endswith('Pattern'):
        return 1, False
    bindings = {port: str(text or '').strip().strip('"') for port, text in (module.get('bindings') or {}).items()}
    entries = lambda port: len(re.findall(r'[^,\s]', re.sub(r'\w*\([^()]*\)|[\w.]+', 'x', bindings.get(port, '').strip('[]'))))
    kind = bindings.get('kind') or 'row'
    if kind == 'holes':
        return 0, True
    if kind == 'points':
        return max(entries('points') - (0 if bindings.get('from') else 1) - entries('skip'), 0), not bindings.get('points', '').startswith('[')
    count = bindings.get('count', '3')
    return (int(count) - 1 - entries('skip'), False) if count.isdigit() else (0, True)


def is_component(module: dict) -> bool:
    cls = module.get('class') or ''
    if (module.get('shows') or {}).get('section') == 'component':      # a class that says so (its knowledge `shows`)
        return True
    if cls in (GROUPING, 'Geometry.Assembly.ComponentsFromBodies') or FASTENERS.match(cls):
        return True
    if cls.startswith('Geometry.'):
        return False
    if isinstance(module.get('part'), bool):
        return module['part']
    return not cls.startswith('Collections.') and not WELDS.search(cls.rsplit('.', 1)[-1])


def is_mate(module: dict) -> bool:
    section = (module.get('shows') or {}).get('section')
    return section == 'mate' if section else bool(MATE.match(module.get('class') or ''))


def loop_counts(source: str) -> dict:
    """{line (from 1): how many times it runs}: the product of the `for each ... in range(n)` loops around it (a range that is not a
    number counts once)."""
    counts, open_loops, depth = {}, [], 0
    for number, text in enumerate(str(source or '').split('\n'), start=1):
        line = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text.split('//', 1)[0])
        product = 1
        for _, n in open_loops:
            product *= n
        counts[number] = product
        loop = LOOP.search(line)
        for char in line:
            if char == '{':
                depth += 1
            elif char == '}':
                depth -= 1
                while open_loops and open_loops[-1][0] > depth:
                    open_loops.pop()
        if loop:
            open_loops.append((depth, int(loop.group(1))))
    return counts


class _Loops:
    """The `for each piece in hinge.foldingParts { ... }` loops of a source, each with a variable of its own: a file that calls three loops'
    variable `piece` means three lists, and `piece` read as the last of them gave the bicycle's chain to its cable housings (2026-12-13)."""
    HEAD = re.compile(r'\bfor\s+each\s+(\w+)\s+in\s+([^{]+)\{')

    def __init__(self, source: str):
        blank = lambda match: re.sub(r'[^\n]', ' ', match.group(0))
        self.text = re.sub(r'//[^\n]*', blank, str(source or ''))        # same length: places in it are places in the source
        bare = re.sub(r'"(?:[^"\\\n]|\\.)*"', blank, self.text)
        self.spans, self.items = [], {}        # spans: (start of the body, its end, the variable, its own name), outer loops first
        for number, head in enumerate(self.HEAD.finditer(bare)):
            depth, end = 1, head.end()
            while end < len(bare) and depth:
                depth += {'{': 1, '}': -1}.get(bare[end], 0)
                end += 1
            own = f'{head.group(1)}__loop{number}'
            self.items[own] = self.scoped(self.text[head.start(2):head.end(2)], head.start())
            self.spans.append((head.end(), end, head.group(1), own))
        self.lines = [0, *(match.end() for match in re.finditer(r'\n', self.text))]

    def scoped(self, text, at: int) -> str:
        """`text`, written at place `at`, with each loop variable it reads under its own name."""
        text = str(text or '')
        for start, end, name, own in reversed(self.spans):      # the innermost loop first: it hides an outer one of the same name
            if start <= at < end:
                text = re.sub(rf'(?<![.\w"]){name}\b(?!\s*=)', own, text)
        return text

    def place(self, module: dict) -> int:
        """Where a module is written: its name on its line (a loop may open on the same line)."""
        line = module.get('line') or 0
        if not 0 < line <= len(self.lines):
            return -1
        start = self.lines[line - 1]
        found = re.compile(rf'\b{re.escape(module["name"])}\b').search(self.text, start)
        return found.start() if found else start

    def statements(self) -> list[str]:
        """The source's statements, each with its loop variables under their own names."""
        out, at = [], 0
        for text in self.text.split(';'):
            own = re.sub(r'^[\s\S]*[{}]', '', text)
            out.append(self.scoped(own, at + len(text) - len(own)).strip())
            at += len(text) + 1
        return out


def record(modules: list[dict], source: str = '', facts=None) -> dict:
    """The assembly's components and mates (see the module docstring). `facts(class) -> dict` gives a class's facts (class_facts.of) for
    the motion a mate leaves; without it the motion is left out."""
    live = [module for module in modules if not module.get('suppressed')]
    by_name = {module['name']: module for module in live}
    runs = loop_counts(source)
    repeat = lambda module: runs.get(module.get('line') or 0, 1)
    loops = _Loops(source)
    statements, loop_items = loops.statements(), loops.items       # piece__loop0 -> hinge.foldingParts
    scoped = {module['name']: {port: loops.scoped(text, loops.place(module)) for port, text in (module.get('bindings') or {}).items()
                               if port in ('solid', 'solids', 'target', 'parent', 'parts', 'ground', 'solidsA', 'solidsB')} for module in live}

    # a part made in context: a project class that makes a solid from another part's output (the cola from glass.inside)
    def in_context(module):
        cls = module.get('class') or ''
        if cls.startswith(('Geometry.', 'Collections.')) or is_component(module) or WELDS.search(cls.rsplit('.', 1)[-1]):
            return False
        if not any(str(row.get('type', '')).startswith(('Solid', 'List<Solid')) for row in module.get('outputs') or []):
            return False
        return any(is_component(by_name.get(reads_from(text) or '', {})) for text in (module.get('bindings') or {}).values())
    made_in_context = {module['name'] for module in live if in_context(module)}
    # a part used only as a cutter (the tool of a boolean or a cut) is a feature of what it cuts, not a part of the assembly
    uses = {}
    for module in live:
        for port, text in (module.get('bindings') or {}).items():
            for name in NAME.findall(str(text or '')):
                uses.setdefault(name, set()).add(port)
    cutters = {name for name, ports in uses.items() if ports and ports <= {'tool', 'tools'}}
    is_part = lambda module: (is_component(module) or module['name'] in made_in_context) and module['name'] not in cutters

    # a part placed by the assembly's layout (top-down, skeleton modelling): its position inputs (x, cz, headX, x0 ...) are bound to the
    # layout's values, and it is drawn where they say; it follows the layout as a mated part follows its parent
    def on_layout(module):
        cls = module.get('class') or ''
        if cls.startswith(('Geometry.', 'Collections.')):
            return False
        return any(POSITION.match(port) and str(text or '').strip() not in ('', '0', '0 m', '0 mm')
                   for port, text in (module.get('bindings') or {}).items())
    laid_out = {module['name'] for module in live if on_layout(module)}

    def held(text, seen, stop_at_groups=False) -> list[dict]:
        """The parts a binding reads, back through materials, placements, mates, indexing (`frameOnAxle.solids[0]`) and let / append lists
        (`forkWithScrews`). A Component (grouping) is looked through for the parts it holds, or, with stop_at_groups, is the answer."""
        found = []
        for name in NAME.findall(str(text or '')):
            if name in seen:
                continue
            seen.add(name)
            module = by_name.get(name)
            if module:
                bindings = scoped[name]
                if module['class'] == GROUPING and stop_at_groups:
                    found.append(module)
                elif is_part(module) and module['class'] != GROUPING:
                    found.append(module)
                else:
                    for port in ('solid', 'solids', 'target'):      # what it was made from: a material, a move, a mate, a boolean's target
                        found += held(bindings.get(port), seen, stop_at_groups)
                continue
            if name in loop_items:                          # a loop's variable stands for the items of what it runs over
                found += held(loop_items[name], seen, stop_at_groups)
            for statement in statements:
                made = re.match(rf'^let\s[\s\S]*?\b{name}\s*=(?!=)([\s\S]*)$', statement)
                added = re.match(rf'^append\s([\s\S]*)\sto\s+{name}$', statement)
                if made:
                    found += held(made.group(1), seen, stop_at_groups)
                if added:
                    found += held(added.group(1), seen, stop_at_groups)
        return found

    holds = {module['name']: held(scoped[module['name']].get('solids') or scoped[module['name']].get('solid'), set())
             for module in live if module['class'] == GROUPING}
    holder = {part['name']: name for name, parts in holds.items() for part in parts}
    inside = set(holder)

    def reached(text) -> list[str]:
        """The components a binding reads (a held part answers for the Component that holds it), in order, each once."""
        names = []
        for part in held(text, set(), stop_at_groups=True):      # `whitePawn.parts` is whitePawn, though its Pawn is shared with blackPawn
            name = part['name'] if part['class'] == GROUPING else holder.get(part['name'], part['name'])
            if name not in names:
                names.append(name)
        return names

    components = [module for module in live if is_part(module) and module['name'] not in inside]
    mates, grounded, mated, parents, placed, set_in_world = [], set(), set(), set(), {}, set()
    welds = []      # [(part, part)]: held together for good, moved by neither
    from mtstudio.language import mt_place
    for module in components:      # placed by its own bindings (placeDx ..., audit AS-014): read before a PlaceSolid that reads it
        if mt_place.texts(module.get('bindings')):
            placed[module['name']] = module['name']
    for module in live:
        bindings = module.get('bindings') or {}
        joined = scoped[module['name']]
        together = module['class'].endswith('.MateSet')      # a Mate set names its own: `parts` move, `ground` stays (AS-087)
        moved = reached(joined.get('parts') if together else joined.get('solid') or joined.get('solids'))
        if PLACEMENT.match(module['class']):
            for part in moved:
                placed.setdefault(part, module['name'])
            continue
        if not is_mate(module):
            continue
        if module['class'] == WELD_JOINT:
            ends = [reached(joined.get(port)) for port in ('solidsA', 'solidsB')]
            welds += [(one, other) for one in ends[0] for other in ends[1] if one != other]
            mates.append({'name': module['name'], 'class': module['class'], 'part': (ends[0] or [None])[0], 'parts': ends[0], 'parent': (ends[1] or [None])[0],
                          'target': 'weld', 'target_ref': '', 'leaves': '', 'count': repeat(module)})
            continue
        if GROUND.match(module['class']):
            grounded.update(moved)
            continue
        parent = (reached(joined.get('ground') if together else joined.get('parent')) or [None])[0]
        target, ref = _target(module, by_name, components)
        leaves = ((facts(module['class']) or {}).get('mate') or {}).get('leaves', '') if facts else ''
        mates.append({'name': module['name'], 'class': module['class'], 'part': moved[0] if moved else None, 'parts': moved, 'parent': parent,
                      'target': target, 'target_ref': ref, 'leaves': leaves, 'count': repeat(module)})
        (mated if parent else set_in_world).update(moved)   # a mate with no parent only puts the part in the world: the base, placed once
        if parent:
            parents.add(parent)

    try:      # Fix on a part module's row (audit AS-005): the file's `fixed [...]` list
        from mtstudio.studio.studio_document import fixed_parts
        fixed_here = set(fixed_parts(source)) if source else set()
    except Exception:       # noqa: BLE001 - a descriptor that does not read fixes nothing
        fixed_here = set()

    welded_on = set()

    def state(module):
        name, bindings = module['name'], module.get('bindings') or {}
        if name in grounded or name in fixed_here or str(bindings.get('grounded', '')).strip() == 'true':
            return 'fixed'
        if FASTENERS.match(module['class']) and name not in mated:
            return 'in hole'                        # a fastener stands in the hole it was put in: the hole places it
        if name in made_in_context and name not in mated:
            return 'in context'                     # made from another part's geometry: it follows that part, no mate needed
        if name in laid_out and name not in mated and name not in parents:
            return 'on layout'                      # drawn where the assembly's layout values say: it follows the layout
        if name in mated:
            return 'mated'
        if name in parents:
            return 'fixed'                          # others are mated onto it (and nothing mates it onto another part)
        if name in welded_on:
            return 'welded'                         # its weld holds it to a part that is held
        if name in set_in_world:
            return 'placed'
        if (module['class'] == GROUPING and bindings.get('at')) or name in placed:
            return 'placed'
        return 'free'
    firm = {module['name'] for module in components if state(module) not in ('free', 'placed')} if welds else set()
    while more := {other for pair in welds for one, other in (pair, pair[::-1]) if one in firm | welded_on} - firm - welded_on:
        welded_on |= more

    from mtstudio.studio.component_marks import unlisted_names
    unlisted = unlisted_names(source or '')      # Reference only, Not in parts list
    rows, counts = [], {}
    line = lambda part: counts.setdefault(list_key(part), {'part': list_key(part)[1], 'class': part['class'], 'count': 0, 'by': {}})      # by: what each module adds
    for module in components:
        within = holds.get(module['name']) or []
        rows.append({'name': module['name'], 'class': module['class'], 'state': state(module), 'count': repeat(module),
                     'holds': sorted({part_name(part['class']) for part in within}),
                     'placed_by': placed.get(module['name']) or ('at' if module['class'] == GROUPING and (module.get('bindings') or {}).get('at') else ''),
                     'transform': mt_place.texts(module.get('bindings')) if placed.get(module['name']) == module['name'] else
                                  _transform(by_name.get(placed.get(module['name']) or ''))})   # one component node: the part and where it is (AS-014)
        for part in () if module['name'] in unlisted else within or [module]:
            if part['name'] in unlisted:
                continue
            row = line(part)
            row['count'] += repeat(module)
            row['by'][part['name']] = row['by'].get(part['name'], 0) + repeat(module)
    for module in live:      # the copies a pattern or a mirror makes are parts too
        if COPIES.match(module['class']):
            more, open_ended = copies_made(module)
            for part in [one for found in held(module['bindings'].get('solids'), set(), stop_at_groups=True) for one in holds.get(found['name']) or [found]]:
                if part['name'] in unlisted:
                    continue
                row = line(part)
                row['count'] += more * repeat(module)
                row['by'][part['name']] = row['by'].get(part['name'], 0) + more * repeat(module)
                if open_ended:
                    row['more'] = True
    return {'components': rows, 'mates': mates, 'parts_list': sorted(counts.values(), key=lambda row: row['part']),
            'welded_together': _one_piece([row['name'] for row in rows if row['name'] not in unlisted], welds),
            'base': [row['name'] for row in rows if row['state'] == 'fixed'],
            'said_fixed': sorted(fixed_here | {row['name'] for row in live if str((row.get('bindings') or {}).get('grounded', '')).strip() == 'true'})}


def _one_piece(names: list[str], welds: list[tuple]) -> bool:
    """Whether welds join all of these parts into one: such an assembly cannot be taken apart, so the assembly above it counts it as one item."""
    if len(names) < 2 or not welds:
        return False
    reached, todo = {names[0]}, [names[0]]
    while todo:
        here = todo.pop()
        for pair in welds:
            if here in pair:
                todo += [name for name in pair if name not in reached]
                reached |= set(pair)
    return set(names) <= reached


def welded_together(source: str) -> bool:
    """The same of an assembly's text, read only when it has a weld between parts."""
    if not re.search(r'(?m)(?:^|[;{}])\s*weld\s+\w|\bWeldJoint\b', source):
        return False
    from mtstudio.studio.studio_commands import list_modules
    try:
        return record(list_modules(source), source)['welded_together']
    except ValueError:
        return False


def _transform(module: dict | None) -> dict:
    """A PlaceSolid's transform texts (dx, dy, dz, angle as written), so the component row shows where the part is; {} for any other placement."""
    if not module or module.get('class') != 'Geometry.Operations.PlaceSolid':
        return {}
    bindings = module.get('bindings') or {}
    return {key: str(bindings[key]).strip() for key in ('dx', 'dy', 'dz', 'angle') if key in bindings}


def _target(module: dict, by_name: dict, components: list[dict]) -> tuple[str, str]:
    """How a mate's target frame is given: (named | part | pick | place | typed, what it reads)."""
    cls, bindings = module['class'], module.get('bindings') or {}
    if cls == 'Geometry.Joints.OriginJoint':
        return 'named', str(bindings.get('parentOrigin') or '"origin"').strip('"')
    if IN_PLACE.match(cls):
        return 'place', str(bindings.get('axis') or bindings.get('axisAt') or '')
    if PICKED.match(cls) or str(bindings.get('toEntity') or '').strip('"') in ('face', 'edge'):
        return 'pick', str(bindings.get('toPoint') or bindings.get('toPoints') or '')
    text = str(bindings.get('toPoint') or '')
    source = reads_from(text)
    point = by_name.get(source or '')
    if point is None:
        return ('part' if source else 'typed'), text            # a point read from an input or another file's output
    if is_component(point) or point['class'] in ('Geometry.Joints.OriginPoint', 'Geometry.Joints.JointOrigin'):
        return 'part', text                                     # a frame a part gives (glass.lip)
    return 'typed', text                                        # a point written in the assembly


def findings(found: dict) -> list[dict]:
    """What the check reports, each with the change to make: [{kind, item, detail}]. Nothing for a model with one part or none."""
    out = []
    if len(found['components']) < 2:
        return out
    if not found['base'] and not any(row['state'] == 'on layout' for row in found['components']):   # a layout-driven assembly's datum is its layout
        out.append({'kind': 'no base', 'item': 'assembly', 'detail': 'no part is fixed: choose Fix in place on the base part '
                                                                       'and mate the others onto it'})
    for row in found['components']:
        if row['state'] == 'free':
            out.append({'kind': 'free', 'item': row['name'], 'detail': f"{row['name']} is not connected: mate it to the part it touches"})
        elif row['state'] == 'placed':
            how = 'its Component at' if row['placed_by'] == 'at' else 'its place bindings' if row['placed_by'] == row['name'] else row['placed_by']
            out.append({'kind': 'placed', 'item': row['name'], 'detail': f"{row['name']} is put in place by coordinates ({how}), not mated: "
                                                                          'mate it onto a frame of the part it sits on'})
    for row in found['mates']:
        for part in set(row['parts']) & set(found.get('said_fixed') or []):
            if row['parent']:
                out.append({'kind': 'fixed part moved', 'item': row['name'],
                            'detail': f"{part} is fixed in place, yet {row['name']} moves it onto {row['parent']}: Float {part}, or mate {row['parent']} onto {part}"})
        if row['target'] == 'typed' and row['parent']:      # a mate with no parent puts the base in the world: it has no parent to give a frame
            out.append({'kind': 'typed target', 'item': row['name'],
                        'detail': f"{row['name']} mates onto coordinates written in the assembly ({row['target_ref']}): give the parent a frame "
                                  '(JointOrigin, or a Point output of its file) and mate onto that, so the part follows it'})
        if not row['part'] and row['target'] != 'weld':
            out.append({'kind': 'no part', 'item': row['name'], 'detail': f"{row['name']} moves nothing that is a part of the assembly"})
    out += _torn(found)
    return out


def _torn(found: dict) -> list[dict]:
    """A weld and a joint that say different things: the joint moves a part, and a weld holds that part to one the joint does not move."""
    welds = [(row['name'], row['part'], row['parent']) for row in found['mates'] if row['target'] == 'weld' and row['part'] and row['parent']]
    if not welds:
        return []
    goes_with = {}      # part: the parts mated onto it
    for row in found['mates']:
        if row['target'] != 'weld' and row['parent']:
            for part in row['parts']:
                goes_with.setdefault(row['parent'], set()).add(part)
    out = []
    for joint in found['mates']:
        if not TURNS_OR_SLIDES.match(joint['class']) or not joint['parent']:
            continue
        moved = set(joint['parts'])
        while more := {part for one in moved for part in goes_with.get(one, ())} - moved:
            moved |= more
        for name, one, other in welds:
            if (one in moved) != (other in moved):
                moves, stays = (one, other) if one in moved else (other, one)
                out.append({'kind': 'weld against joint', 'item': name,
                            'detail': f"{moves} is welded to {stays}, but {joint['name']} moves only {moves}: fix {stays} onto {moves} if it goes along, or take the weld away"})
    return out


def _wireframe(root, path: str, source: str) -> dict:
    """The bodies of this text's build: the one the window already made (kept), so this costs nothing new. {} for a text that does not build."""
    if not path:
        return {}
    try:
        from mtstudio.studio.studio_source_editing import authored_workspace
        workspace = authored_workspace(root, path, source)
    except Exception:       # noqa: BLE001 - the text reading stands without the build
        return {}
    return (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}


def bought_name(number: str, description: str, standard: str) -> str:
    """'Hex head bolt M6x30' from 'ISO 4017 M6x30', 'Hex head bolt' and 'ISO 4017': what it is, then its size (and class)."""
    size = number[len(standard):].strip() if standard and number.startswith(standard) else number
    said = re.split(r',|:', description)[0].strip()
    return said if not size or size in said else f'{said} {size}'.strip()


EACH = re.compile(r'\.each_\w+\[\d+\]')      # a turn of a `for each` loop in a body's path


def with_bought_parts(found: dict, meshes) -> dict:
    """The record with the screws, washers, nuts, rivets, keys ... the build made on lines of their own, counted: the text only knows that a set of
    screws is there, and the list said 'FastenersInHoles x1' (2026-12-14). One that was not drawn, or has no number, keeps the line of its class."""
    from mtstudio.kernel.mesh_origin import COMPONENT_FILE, chain_of, is_fastener, listed
    drawn, lines = set(), {}
    for mesh in listed(meshes):
        properties = mesh.get('properties') or {}
        number, description, standard = (str(properties.get(key) or '').strip() for key in ('Part number', 'Description', 'Standard'))
        if not number:
            continue
        step = lambda link: EACH.sub('', str(link.get('instance_path') or ''))
        own = [link for link in chain_of(mesh)[:-1] if step(link).count('.') == 1]      # the steps of this file it came out of
        if any(not str(link.get('source_path') or '').startswith('Standard Library/') for link in own):
            continue                     # inside a part or sub-assembly put in: that is the line
        maker = next((link for link in own if is_fastener(link.get('source_path'))), None)
        if maker is None and (not own or any(link.get('source_path') == COMPONENT_FILE for link in own)):
            continue                     # a pipe bend grouped in a Component: the Component is the line
        if maker is not None:
            drawn.add(re.sub(r'\[\d+\]$', '', step(maker).split('.', 1)[1]))
        material = str(mesh.get('material') or '')
        row = lines.setdefault((number, description, material), {'part': bought_name(number, description, standard), 'class': '', 'number': number, 'material': material, 'count': 0})
        row['count'] += 1
    if not lines:
        return found
    kept = []
    for row in found['parts_list']:
        left = {name: count for name, count in row.get('by', {}).items() if name not in drawn}
        if not FASTENERS.match(row['class']) or left == row.get('by'):
            kept.append(row)
        elif left:
            kept.append({**row, 'count': sum(left.values()), 'by': left})
    made = list(lines.values())
    for row in made:      # the same screw in two materials: say which
        if sum(other['part'] == row['part'] for other in made) > 1 and row['material']:
            row['said'] = f"{row['part']}, {row['material']}"
    made = [{**{key: value for key, value in row.items() if key != 'said'}, 'part': row.get('said') or row['part']} for row in made]
    return {**found, 'parts_list': sorted(kept + made, key=lambda row: row['part'])}


def built_record(root, path: str, source: str, found: dict) -> dict:
    """The record with what only the build knows: the bought parts it made."""
    return with_bought_parts(found, _wireframe(root, path, source).get('meshes') or [])


def build_findings(root, path: str, source: str) -> list[dict]:
    """The mates the build found undone (audit AS-002 round 3): each Mate, frame joint and Constrain leaves a record on its part, measured again after
    the build (kernel/geometry_mate_check); one a later mate or move undid is a finding of the assembly check too, not only a build warning. The
    build is the one the window already made of this text (kept), so this costs nothing new; a text that does not build has none."""
    wireframe, out = _wireframe(root, path, source), []
    for row in wireframe.get('mate_warnings') or []:
        name, _, text = str(row).partition(': ')
        if name and text:
            out.append({'kind': 'mate undone', 'item': name, 'detail': f'{name} {text}'})
    from mtstudio.studio.studio_library_workspace import output_warnings
    for row in output_warnings(wireframe):      # two joint origins of one name on a part (MT review B6)
        name, _, text = str(row).partition(': ')
        if text.startswith('The part already has a joint origin called'):
            out.append({'kind': 'joint origin twice', 'item': name, 'detail': f'{name}: {text}'})
    return out
