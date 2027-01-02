"""The product structure a model is written with in STEP and in the native document (XBF): the levels of the assembly, each part named after its part
file, and a part or sub-assembly used several times written once and placed several times (gap audit AS-157, 2026-12-13).

The levels are read from each body's own call chain (mesh_origin). For an assembly that inserts the sub-assembly Pair twice:

    Main > p1: Pair > block: Block, pin: Pin
         > p2: Pair (the same one, at another place)

A body the model makes itself stands in its level under its own name; the bodies of one list output stand in a group of the output's name. A part file
that gives several bodies is a group of them. A model that is one body is one part, with no group around it.

A screw, nut or washer of the library is one product under its part number ("ISO 4762 M8x25"), placed once for each one in the model; each copy has the name of
its output (as a Toolbox part has in SolidWorks: the part is the standard item, the component in the tree is this one of them).
"""
from __future__ import annotations

import json
from collections import Counter

import numpy

from mtstudio.kernel.mesh_origin import Roles, chain_of, is_fastener, last_name

# operations that move a body rigidly and change nothing else, so a part they moved is still the part, at another place
MOVES = frozenset({'placeOnPath', 'mateFaces', 'asBuiltJoint', 'placeByMatrix', 'translateSolid', 'placeSolid', 'mateSolid', 'mateSolids', 'rigidJoint', 'revoluteJoint',
                   'sliderJoint', 'cylindricalJoint', 'ballJoint', 'planarJoint', 'pinSlotJoint', 'screwJoint', 'originJoint', 'explodeSolid', 'rotateSolid', 'groundMove',
                   'moveCopy', 'constrainSolid', 'mateSet', 'componentPattern', 'componentMirror', 'universalJoint', 'generalJoint', 'alignSolid', 'layOnFace', 'moveToTouch'})
SAME = 1e-9      # metres, and the turn: two places closer than this are one


class Product:
    """One product of the file: a part (mesh, shape) or an assembly of others (children: [(name of the copy, Product, 4x4 place)])."""

    def __init__(self, name, mesh=None, shape=None, group=''):
        self.name, self.mesh, self.shape, self.group, self.children = name, mesh, shape, group, []

    @property
    def is_part(self):
        return self.shape is not None


def matrix_of(trsf):
    return numpy.array([[trsf.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)] + [[0.0, 0.0, 0.0, 1.0]])


def trsf_of(matrix):
    from OCP.gp import gp_Trsf
    trsf = gp_Trsf()
    trsf.SetValues(*[float(value) for row in matrix[:3] for value in row])
    return trsf


def _inverse(matrix):
    out = numpy.eye(4)
    out[:3, :3] = matrix[:3, :3].T
    out[:3, 3] = -out[:3, :3] @ matrix[:3, 3]
    return out


def _is(matrix, other=None):
    return bool(numpy.allclose(matrix, numpy.eye(4) if other is None else other, atol=SAME, rtol=0))


class _Reader:
    """Reads each body's levels, and the place of each of them in the model."""

    def __init__(self, root):
        import re
        self.roles, self.operations, self.word = Roles(root or '.'), {}, re.compile(r'\boperation\s+(\w+)\s*[;{]')
        self.root, self.copies = root, {}

    def operation(self, path):
        if path not in self.operations:
            try:
                found = self.word.search((self.roles.root / path).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                found = None
            self.operations[path] = found.group(1) if found else ''
        return self.operations[path]

    def place_after(self, mesh, chain, index):
        """(the 4x4 move the model gave the body after step `index` of its chain, whether a mirror made the opposite hand of it, what it was before):
        the moves are the outside of its recipe, one for each step that only moves. The opposite hand is a part of its own, so it has no move."""
        from mtstudio.kernel.geometry_kernel import _canonical, _trsf_of
        place, spec, opposite = numpy.eye(4), mesh.get('build'), False
        for link in reversed(chain[index + 1:]):
            path = str(link.get('source_path') or '')
            if not path.startswith('Standard Library/') or self.operation(path) not in MOVES:
                continue
            if not isinstance(spec, dict) or spec.get('op') != 'transform':
                break
            trsf = _trsf_of(spec)
            opposite ^= bool(trsf.IsNegative())
            place, spec = place @ matrix_of(trsf), spec.get('base')
        return (numpy.eye(4) if opposite else place), opposite, _canonical(spec) if isinstance(spec, dict) else ''

    def levels(self, mesh):
        """[(key, name of the copy, name of the file, is part, place, opposite hand)] from the outermost sub-assembly in to the part; [] for a body of the model."""
        chain = chain_of(mesh)
        if not self.root or len(chain) < 2:
            return []
        out = []
        for index in range(len(chain) - 2, -1, -1):
            path = str(chain[index].get('source_path') or '')
            standard = path.startswith('Standard Library/')
            if standard and not is_fastener(path):
                continue
            level = not standard and self.roles.is_assembly(path)
            place, opposite, body = self.place_after(mesh, chain, index)
            # the same body of one part again: a copy of the part (a pattern, or a part two modules place), so it is the next one
            own = (tuple((link.get('instance_path'), link.get('output_port')) for link in chain[:index + 1]), opposite, body)
            turn = self.copies[own] = self.copies.get(own, 0) + 1
            props = mesh.get('properties') or {}
            named = (props.get('Name') or props.get('Part number')) if standard else ''
            copy, label = last_name(chain[index].get('instance_path')), str(mesh.get('label') or '')
            if standard and not out and label and '[' not in label:      # placed by the model itself: what the model calls it, not the step that made it
                copy = label
            out.append(((chain[index].get('instance_path'), opposite, turn), copy,
                        named or path.rsplit('/', 1)[-1].removesuffix('.mt'), not level, place, opposite))
            if not level:
                break
        return out


def _hardware(mesh):
    """(4x4 place, what it is) of a body that is a library screw, nut or washer, however it was moved; None for any other body or one that was cut or mirrored."""
    from mtstudio.kernel.geometry_kernel import _canonical, _trsf_of
    from mtstudio.kernel.sketch import plane_basis
    spec, place = mesh.get('build'), numpy.eye(4)
    while isinstance(spec, dict) and spec.get('op') == 'transform':
        trsf = _trsf_of(spec)
        if trsf.IsNegative() or abs(trsf.ScaleFactor() - 1.0) > 1e-9:
            return None
        place, spec = place @ matrix_of(trsf), spec.get('base')
    if not isinstance(spec, dict) or spec.get('op') != 'fastener':
        return None
    own = numpy.eye(4)
    own[:3, :3] = numpy.array(plane_basis(list(spec['axis'])), dtype=float).T
    own[:3, 3] = spec['origin']
    return place @ own, _canonical({key: value for key, value in spec.items() if key not in ('origin', 'axis')})


def _hardware_once(shapes):
    """The bodies, with each screw, nut and washer equal to an earlier one given that one's shape at its own place, so the file holds it once."""
    from OCP.TopLoc import TopLoc_Location
    first, out = {}, []
    for mesh, shape in shapes:
        found = _hardware(mesh)
        if found:
            place, what = found
            key = (what, _dress(mesh))
            if key in first:
                known, at = first[key]
                shape = known.Moved(TopLoc_Location(trsf_of(place @ _inverse(at))))
            else:
                first[key] = (shape, place)
        out.append((mesh, shape))
    return out


class _Copy:
    """One placed part or sub-assembly of the model, before equal ones are found."""

    def __init__(self, name, title, part):
        self.name, self.title, self.part, self.places, self.children, self.bodies = name, title, part, [], {}, []

    def place(self):
        """Where it stands: the place its bodies agree on, else the model's own origin (its parts are then given in the model's coordinates)."""
        first = self.places[0] if self.places else numpy.eye(4)
        return first if all(_is(place, first) for place in self.places) else numpy.eye(4)


def product_tree(shapes, title, root=None) -> Product:
    """The model's products. `shapes`: [(mesh, shape)]; `root`: the library, to read which files are assemblies (without it every body is the model's own)."""
    reader, top = _Reader(root), _Copy('', title, False)
    port_of = lambda mesh: str(mesh.get('output_port') or 'parts').split('[')[0]
    rows = [(mesh, shape, reader.levels(mesh)) for mesh, shape in _hardware_once(shapes)]
    own = Counter(port_of(mesh) for mesh, _, levels in rows if not levels)
    for mesh, shape, levels in rows:
        here = top
        for key, name, kind, part, place, opposite in levels:
            copy = here.children.get(key)
            if copy is None:
                copy = here.children[key] = _Copy(name, kind + (' opposite hand' if opposite else ''), part)
            copy.places.append(place)
            here = copy
        if here is top and (own[port_of(mesh)] > 1 or '[' in str(mesh.get('output_port') or '')):      # the bodies of one list output of the model
            key = ('output', port_of(mesh))
            here = top.children.setdefault(key, _Copy(key[1], key[1], False))
        here.bodies.append((mesh, shape))
        here.children.setdefault(('body', len(here.bodies)), None)
    made, names = {}, set()
    tree = _product(top, numpy.eye(4), made, names)
    if len(shapes) == 1 and len(tree.children) == 1 and _leaf(tree) is not None:
        leaf = _leaf(tree)      # one body: the file is that part, under the model's name
        if _is(leaf[1]):
            leaf[0].name = title
            return leaf[0]
    return tree


def _leaf(product):
    place = numpy.eye(4)
    while not product.is_part:
        if len(product.children) != 1:
            return None
        _, product, step = product.children[0]
        place = place @ step
    return product, place


_DRESS = ('material', 'color', 'density', 'properties', 'note', 'summary', 'layer', 'attributes')


def _dress(mesh):
    return json.dumps({key: mesh.get(key) for key in _DRESS if mesh.get(key)}, sort_keys=True, default=str)


def _part(mesh, shape, name, at, made, names, group):
    """(the part's product, its 4x4 place in the model): the body in the coordinates of `at` (where its part stands), or in its own for a body of the model."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.geometry_ports import moved
    world = matrix_of(shape.Location().Transformation())
    if at is None:
        at = world
    inside = _inverse(at) @ world
    plain = shape.Located(TopLoc_Location())
    number = next((number for number, known in enumerate(made.setdefault(('bodies', hash(plain)), [])) if known.IsSame(plain)), None)
    if number is None:
        number = len(made['bodies', hash(plain)])
        made['bodies', hash(plain)].append(plain)
    from mtstudio.kernel.geometry_face_marks import moved as moved_marks
    marks = moved_marks(mesh['face_marks'], trsf_of(_inverse(at))) if mesh.get('face_marks') else []      # on the part's own place, so copies stay one product
    painted = [{**record, 'point': (_inverse(at) @ numpy.array([*record['point'][:3], 1.0]))[:3].tolist(),
                **({'facing': (_inverse(at)[:3, :3] @ numpy.array(record['facing'][:3], dtype=float)).tolist()} if record.get('facing') else {})}
               for record in mesh.get('face_colours') or []]      # also on the part's own place: two copies of a painted part are one product
    key = (name, hash(plain), number, tuple((record.get('colour'), record.get('finish'), *(round(c, 7) + 0.0 for c in record['point'])) for record in painted), tuple((row['text'], *(round(c, 7) + 0.0 for c in row['point'])) for row in marks), tuple(numpy.round(inside, 8).ravel() + 0.0),
           _dress(mesh))
    if key not in made:
        body = plain if _is(inside) else BRepBuilderAPI_Transform(plain, trsf_of(inside), True).Shape()
        if body is plain and made.setdefault(('written', hash(plain), number), key) != key:      # one body, dressed or named two ways: two products
            from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
            body = BRepBuilderAPI_Copy(body, True, False).Shape()
        row = {**mesh, 'label': name}
        if mesh.get('holes'):
            row['holes'] = moved(mesh['holes'], trsf_of(_inverse(at)))
        if marks:
            row['face_marks'] = marks
        if painted:
            row['face_colours'] = painted
        made[key] = Product(_free(name, names), row, body, group)
    return made[key], at


def _free(name, names):
    """A product name of its own: other programs take two products of one name for one part."""
    found, number = name, 1
    while found.casefold() in names:
        number += 1
        found = f'{name} {number}'
    names.add(found.casefold())
    return found


def _product(copy, at, made, names):
    """The product of a level (or a part of several bodies), each child once and placed in its coordinates (`at`: where it stands in the model)."""
    own, rows, used = _inverse(at), [], set()

    def add(name, product, place):
        rows.append((_free(name, used), product, own @ place))
    bodies = iter(copy.bodies)
    for key, child in copy.children.items():
        if child is None:
            mesh, shape = next(bodies)
            label = str(mesh.get('label') or 'part')
            product, place = _part(mesh, shape, label, None, made, names, str(mesh.get('output_port') or 'parts').split('[')[0] or 'parts')
            add(label, product, place)
        elif child.part and len(child.bodies) == 1:
            hardware = _hardware(child.bodies[0][0])
            place = hardware[0] if hardware else child.place()
            product, _ = _part(*child.bodies[0], child.title, place, made, names, child.title)
            add(child.name, product, place)
        else:
            place = child.place()
            add(child.name, _level(child, place, made, names), place)
    tree = Product(copy.title)
    if copy.title:
        names.add(copy.title.casefold())
    tree.children = rows
    return tree


def _level(copy, at, made, names):
    """The product of a sub-assembly or of a part of several bodies; the same one for every copy that holds the same parts at the same places."""
    own, trial = _inverse(at), []
    inner = set(names)
    built = _product(copy, at, made, inner)
    trial = tuple((name, id(product), tuple(numpy.round(place, 8).ravel() + 0.0)) for name, product, place in built.children)
    key = ('level', copy.title, trial)
    if key not in made:
        names |= inner
        built.name = copy.title if not any(other[0] == 'level' and other[1] == copy.title for other in made) else _free(copy.title, names)
        made[key] = built
    return made[key]


def product_ids(tree, *, material_in_name=True) -> dict:
    """{product name as written: (its STEP id, its description)} for the parts that have a part number. An id stands for one product, so parts that share a
    number (a left and a right hand under one number) have their name behind it."""
    parts, seen, stack = [], set(), [tree]
    while stack:
        product = stack.pop()
        if id(product) in seen:
            continue
        seen.add(id(product))
        if product.is_part:
            parts.append(product)
        stack += [child for _, child, _ in product.children]
    props = {id(part): part.mesh.get('properties') or {} for part in parts}
    shared = Counter(str(row['Part number']).casefold() for row in props.values() if row.get('Part number'))
    found = {}
    for part in parts:
        row, material = props[id(part)], part.mesh.get('material')
        number = str(row.get('Part number') or '')
        if number:
            name = part.name + (f' [{material}]' if material and material_in_name else '')
            found[name] = (number if shared[number.casefold()] == 1 else f'{number} ({part.name})', str(row.get('Description') or ''))
    return found


def write_tree(main, tree, *, pmi=True, material_in_name=True):
    """The products as labels of an XCAF document, with names, colours, layers, materials, notes and (pmi) hole dimensions."""
    from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB, Quantity_TOC_sRGB
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool
    from mtstudio.kernel import materials
    from mtstudio.kernel.geometry_exchange_tools import annotate_part, set_name
    from mtstudio.kernel.ops.make import face_colour_map
    shape_tool, color_tool, labels = XCAFDoc_DocumentTool.ShapeTool_s(main), XCAFDoc_DocumentTool.ColorTool_s(main), {}

    def part(product):
        mesh, shape = product.mesh, product.shape
        label = shape_tool.AddShape(shape, False)
        material = mesh.get('material')
        set_name(label, product.name + (f' [{material}]' if material and material_in_name else ''))
        if mesh.get('color'):
            color_tool.SetColor(label, Quantity_Color(*materials.rgb(mesh['color']), Quantity_TOC_RGB), XCAFDoc_ColorGen)
        if mesh.get('face_colours') and pmi:   # Manage > Materials > Appearance: a colour on some faces (ops/make.py); sRGB: the colour the user typed
            for face, colour in face_colour_map(shape, mesh['face_colours']):
                color_tool.SetColor(shape_tool.AddSubShape(label, face), Quantity_Color(*materials.rgb(colour), Quantity_TOC_sRGB), XCAFDoc_ColorSurf)
        try:      # AP242: layer, material, user attributes, note, hole diameters as semantic PMI (geometry_exchange_tools)
            annotate_part(main, shape_tool, label, mesh, shape, product.group, pmi=pmi)
        except Exception:
            if not pmi:
                raise
        return label

    def label_of(product):
        if id(product) not in labels:
            if product.is_part:
                labels[id(product)] = part(product)
            else:
                label = labels[id(product)] = shape_tool.NewShape()
                set_name(label, product.name)
                for name, child, place in product.children:
                    component = shape_tool.AddComponent(label, label_of(child), TopLoc_Location() if _is(place) else TopLoc_Location(trsf_of(place)))
                    set_name(component, name)
        return labels[id(product)]
    label_of(tree)
    shape_tool.UpdateAssemblies()
