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
FASTENERS = re.compile(r'^Geometry\.Hardware\.(FastenerPart|FastenerInHole|IsoScrew|IsoHexBolt|IsoNut|IsoWasher|IsoFastenerStack|IsoFastenerSeries|'
                       r'IsoThreadedRod|StandardPart|TurnedFastener|TurnedFasteners|TurnedFastenersAt)$')
WELDS = re.compile(r'Weld(?!ment)|WeldAtContact|Bead')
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


def record(modules: list[dict], source: str = '', facts=None) -> dict:
    """The assembly's components and mates (see the module docstring). `facts(class) -> dict` gives a class's facts (class_facts.of) for
    the motion a mate leaves; without it the motion is left out."""
    live = [module for module in modules if not module.get('suppressed')]
    by_name = {module['name']: module for module in live}
    runs = loop_counts(source)
    repeat = lambda module: runs.get(module.get('line') or 0, 1)
    statements = [re.sub(r'^[\s\S]*[{}]', '', text).strip() for text in re.sub(r'//[^\n]*', '', str(source or '')).split(';')]
    loop_items = dict(re.findall(r'\bfor\s+each\s+(\w+)\s+in\s+([^{]+)\{', re.sub(r'//[^\n]*', '', str(source or ''))))   # piece -> hinge.foldingParts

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
                bindings = module.get('bindings') or {}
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

    holds = {module['name']: held((module.get('bindings') or {}).get('solids') or (module.get('bindings') or {}).get('solid'), set())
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
    from mtstudio.language import mt_place
    for module in components:      # placed by its own bindings (placeDx ..., audit AS-014): read before a PlaceSolid that reads it
        if mt_place.texts(module.get('bindings')):
            placed[module['name']] = module['name']
    for module in live:
        bindings = module.get('bindings') or {}
        moved = reached(bindings.get('solid') or bindings.get('solids'))
        if PLACEMENT.match(module['class']):
            for part in moved:
                placed.setdefault(part, module['name'])
            continue
        if not is_mate(module):
            continue
        if GROUND.match(module['class']):
            grounded.update(moved)
            continue
        parent = (reached(bindings.get('parent')) or [None])[0]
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
        if name in set_in_world:
            return 'placed'
        if (module['class'] == GROUPING and bindings.get('at')) or name in placed:
            return 'placed'
        return 'free'

    rows, counts = [], {}
    for module in components:
        within = holds.get(module['name']) or []
        rows.append({'name': module['name'], 'class': module['class'], 'state': state(module), 'count': repeat(module),
                     'holds': sorted({part['class'].rsplit('.', 1)[-1] for part in within}),
                     'placed_by': placed.get(module['name']) or ('at' if module['class'] == GROUPING and (module.get('bindings') or {}).get('at') else ''),
                     'transform': mt_place.texts(module.get('bindings')) if placed.get(module['name']) == module['name'] else
                                  _transform(by_name.get(placed.get(module['name']) or ''))})   # one component node: the part and where it is (AS-014)
        for part in within or [module]:
            row = counts.setdefault(part['class'], {'part': part['class'].rsplit('.', 1)[-1], 'class': part['class'], 'count': 0})
            row['count'] += repeat(module)
    return {'components': rows, 'mates': mates, 'parts_list': sorted(counts.values(), key=lambda row: row['part']),
            'base': [row['name'] for row in rows if row['state'] == 'fixed']}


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
        out.append({'kind': 'no base', 'item': 'assembly', 'detail': 'no part is fixed: ground the base part (Component grounded, or Ground) '
                                                                       'and mate the others onto it'})
    for row in found['components']:
        if row['state'] == 'free':
            out.append({'kind': 'free', 'item': row['name'], 'detail': f"{row['name']} is not connected: mate it to the part it touches"})
        elif row['state'] == 'placed':
            how = 'its Component at' if row['placed_by'] == 'at' else 'its place bindings' if row['placed_by'] == row['name'] else row['placed_by']
            out.append({'kind': 'placed', 'item': row['name'], 'detail': f"{row['name']} is put in place by coordinates ({how}), not mated: "
                                                                          'mate it onto a frame of the part it sits on'})
    for row in found['mates']:
        if row['target'] == 'typed' and row['parent']:      # a mate with no parent puts the base in the world: it has no parent to give a frame
            out.append({'kind': 'typed target', 'item': row['name'],
                        'detail': f"{row['name']} mates onto coordinates written in the assembly ({row['target_ref']}): give the parent a frame "
                                  '(JointOrigin, or a Point output of its file) and mate onto that, so the part follows it'})
        if not row['part']:
            out.append({'kind': 'no part', 'item': row['name'], 'detail': f"{row['name']} moves nothing that is a part of the assembly"})
    return out


def build_findings(root, path: str, source: str) -> list[dict]:
    """The mates the build found undone (audit AS-002 round 3): each Mate, frame joint and Constrain leaves a record on its part, measured again after
    the build (kernel/geometry_mate_check); one a later mate or move undid is a finding of the assembly check too, not only a build warning. The
    build is the one the window already made of this text (kept), so this costs nothing new; a text that does not build has none."""
    if not path:
        return []
    try:
        from mtstudio.studio.studio_source_editing import authored_workspace
        workspace = authored_workspace(root, path, source)
    except Exception:       # noqa: BLE001 - the text check stands without the build
        return []
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    out = []
    for row in wireframe.get('mate_warnings') or []:
        name, _, text = str(row).partition(': ')
        if name and text:
            out.append({'kind': 'mate undone', 'item': name, 'detail': f'{name} {text}'})
    return out


# ---------------------------------------------------------------- the part file of each output (bill of materials, audit AS-023)
OUTPUT = re.compile(r'\boutput\s+Solid\s+([A-Za-z_]\w*)\s+source\s+algorithm\.([A-Za-z_]\w*)\.[A-Za-z_]\w*\s*;')


def part_files(source: str) -> dict:
    """{output name: (part file class, configuration)} for each Solid output of an assembly that comes from an inserted part: the output's module
    is followed back through its `solid` binding (mates, joints, placements) to the component it moves. The configuration is that component's
    own inputs other than where it is drawn (POSITION), as `name=value` lines, so two legs of one file and one size are one line of the bill of
    materials, and a bolt and a pin that happen to be the same size are two (SolidWorks lists by part file and configuration)."""
    from mtstudio.studio.studio_commands import list_modules
    try:
        modules = list_modules(source)
    except Exception:       # a text that does not read: the bill of materials groups by geometry as before
        return {}
    by_name = {module['name']: module for module in modules}

    def component(name, seen=()):
        module = by_name.get(name)
        if not module or name in seen:
            return None
        if is_component(module) and module.get('class') != GROUPING:
            return module
        return component(reads_from((module.get('bindings') or {}).get('solid')), (*seen, name))
    found = {}
    for output, module_name in OUTPUT.findall(source or ''):
        part = component(module_name)
        if part:
            config = ';'.join(f'{key}={value}' for key, value in sorted((part.get('bindings') or {}).items()) if not POSITION.match(key))
            found[output] = (part['class'], config)
    return found
