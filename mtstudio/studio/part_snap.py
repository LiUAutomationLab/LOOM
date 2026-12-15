"""Put a part where the user clicks, mated (gap audit 2026-12-13, AS-022, AS-025, AS-026): `component.snap`.

  component.snap {class, configuration?, name?, at?: [x, y, z], way?: [nx, ny, nz], parent?: module.port, entity?: face | edge}     (metres, the assembly's axes)

Where the part goes, the first that fits:
  1. its joint origin onto one of the same name on an assembly part (OriginJoint): on the part clicked, or, with no click, on the only part that has it free
  2. its joint origin onto the hole, or the spot on the face, that was clicked (Mate)
  3. its round rim onto the rim of the hole clicked (Constrain insert); the rim under its head when it has one
  4. its lowest flat face onto the flat face clicked, at the click (Constrain coincident)
  5. nothing to sit on: it stands at the click, not mated, and the answer says so

A part tells how it mates with a Joint origin (Geometry.Joints.JointOrigin) in its own file. Its axis points out of the face it goes on: up, for a screw
in a plate, as the frames of skills/assembly-mating. `component.fits` reads what a class brings: its origins, and where the assembly has the same."""
from __future__ import annotations

import math
import re

ROUND_FIT = 1.0e-4       # metres: a shank this much wider than its hole is a press fit, not another size
EVEN = 1e-6


def _outputs_of(root, source, name):
    from mtstudio.studio import studio_commands as sc
    method = sc._method(root, sc._row(source, name)['class'])
    shown = sc._shown_port(method) or next((row for row in method.get('outputs', []) if row['type'] in ('Solid', 'List<Solid>')), None)
    if not shown or shown['type'] not in ('Solid', 'List<Solid>'):
        raise ValueError(f'{name} has no solid to put in place')
    return shown


def bodies_of(root, path: str, source: str, reference: str, kind: str = 'Solid') -> list[tuple[str, dict]]:
    """[(reference, mesh record with `build` and `ports`)]: the bodies of one result of the file (`block.solid`, `frame.parts`), as the build makes them."""
    from mtstudio.language.mt_source_document import sections
    from mtstudio.studio.studio_source_editing import authored_workspace
    signature = next(row for row in sections(source) if row['name'] == 'methodSignature')
    body = re.sub(r'\boutput\s[^;]*;', '', signature['body']).rstrip()
    if '[' in reference:
        algorithm = next(row for row in sections(source) if row['name'] == 'algorithm')
        at = algorithm['end'] - 1
        source, wanted = source[:at].rstrip() + f'\n    let Solid snapBody = {reference};\n  ' + source[at:], 'snapBody'
    else:
        wanted = reference
    variant = source[:signature['open'] + 1] + body + f'\n    output {kind} snapParts source steps.{wanted};\n  ' + source[signature['end'] - 1:]
    workspace = authored_workspace(root, path, variant)
    wire = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    meshes = [whole for whole in map(_with_build, wire.get('meshes') or []) if whole]
    if not meshes:
        raise ValueError(str(workspace.get('compilation_error') or workspace.get('evaluation_error') or f'{reference} does not build'))
    return [(reference if kind == 'Solid' else f'{reference}[{index}]', mesh) for index, mesh in enumerate(meshes)]


def _with_build(mesh):
    """A body with the recipe it is built by; a plain cylinder or sphere carries only its numbers. None for a surface."""
    from mtstudio.kernel.geometry_kernel import spec_of
    try:
        return {**mesh, 'build': spec_of(mesh)}
    except ValueError:
        return None


def origins_of(mesh: dict) -> list[dict]:
    return [port for port in mesh.get('ports') or [] if port.get('kind') == 'joint']


def _shape(mesh):
    from mtstudio.kernel.geometry_kernel import build_shape
    return build_shape(mesh['build'])


def _rims(shape) -> list[dict]:
    """The whole circles among a shape's edges: centre, axis, radius, a point on it away from its seam, and the flat faces beside it."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    from mtstudio.kernel.geometry_kernel import _unique_edges
    rows = []
    for edge in _unique_edges(shape):
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_Circle or curve.LastParameter() - curve.FirstParameter() < 2 * math.pi - 1e-6:
            continue
        circle = curve.Circle()
        centre, axis, on = circle.Location(), circle.Axis().Direction(), curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
        rows.append({'edge': edge, 'centre': [centre.X(), centre.Y(), centre.Z()], 'axis': [axis.X(), axis.Y(), axis.Z()], 'radius': circle.Radius(), 'on': [on.X(), on.Y(), on.Z()]})
    return rows


def _flats(shape) -> list[dict]:
    """The flat faces: outward normal, centre of area, area, a point on the face nearest that centre, and the face."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    rows = []
    for face in _unique_faces(shape):
        normal = _face_normal(face)
        if normal is None:
            continue
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        middle = props.CentreOfMass()
        near = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(middle).Vertex(), face)
        on = near.PointOnShape2(1) if near.IsDone() else middle
        rows.append({'face': face, 'normal': [float(value) for value in normal], 'centre': [middle.X(), middle.Y(), middle.Z()], 'area': props.Mass(), 'on': [on.X(), on.Y(), on.Z()]})
    return rows


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _around(rim, flats) -> dict | None:
    """The flat face a rim is cut in or bounds: the widest one that has the rim on it and is square to its axis."""
    from mtstudio.kernel.geometry_kernel import _unique_edges
    beside = [flat for flat in flats if abs(abs(_dot(flat['normal'], rim['axis'])) - 1) < 1e-6 and any(edge.IsSame(rim['edge']) for edge in _unique_edges(flat['face']))]
    return max(beside, key=lambda flat: flat['area'], default=None)


def hole_at(shape, point, entity='face') -> dict | None:
    """The hole clicked: {radius, rim (its end nearest the click), way (out of the part there), face, end: (rim, face) of its other end}; None when the
    click is not on a hole."""
    from mtstudio.kernel.geometry_component_copies import _off_wall
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    holes = holes_of(shape)
    if not holes:
        return None
    hole = min(holes, key=lambda row: _off_wall(point, row))
    if _off_wall(point, hole) > (2e-4 if entity == 'face' else 5e-4):
        return None
    inside = lambda rim: (abs(abs(_dot(rim['axis'], hole['axis'])) - 1) < 1e-6 and
                          math.dist(rim['centre'], [a + d * _dot([c - b for c, b in zip(rim['centre'], hole['at'])], hole['axis']) for a, d in zip(hole['at'], hole['axis'])]) < 1e-6)
    flats, rims = _flats(shape), [rim for rim in _rims(shape) if inside(rim) and rim['radius'] >= hole['radius'] - EVEN and rim['radius'] <= hole['widest'] + EVEN]
    rims = [(rim, _around(rim, flats)) for rim in rims]
    rims = [row for row in rims if row[1]]
    if not rims:
        return None
    far = lambda row: round(math.dist(row[0]['centre'], point), 7)
    rim, face = min(rims, key=lambda row: (far(row), row[0]['radius']))
    ends = [row for row in rims if abs(row[0]['radius'] - hole['radius']) <= EVEN and math.dist(row[0]['centre'], rim['centre']) > EVEN]
    return {'radius': hole['radius'], 'rim': rim, 'way': face['normal'], 'face': face, 'end': max(ends, key=far, default=None)}


def seat_rim(shape, radius: float) -> tuple[dict, dict, bool] | None:
    """The rim of a round part that goes on a hole of `radius`: (rim, the flat face beside it, whether that is the underside of a head). Without a head
    it is the lower end of the shank."""
    flats, found = _flats(shape), []
    for rim in _rims(shape):
        if 0.4 * radius <= rim['radius'] <= radius + ROUND_FIT and (face := _around(rim, flats)):
            headed = _reaches_past(face, rim)
            found.append((0 if headed else 1, -round(rim['radius'], 7), rim['centre'][2], len(found), rim, face, headed))
    return min(found)[4:] if found else None


def _reaches_past(face, rim) -> bool:
    """Whether the flat face goes on outside the rim (the underside of a head), so the rim is its inner edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    from mtstudio.kernel.geometry_kernel import _unique_edges
    curves = [BRepAdaptor_Curve(edge) for edge in _unique_edges(face['face'])]
    return any(curve.GetType() != GeomAbs_Circle or curve.Circle().Radius() > rim['radius'] + EVEN for curve in curves)


def lowest_flat(bodies) -> tuple[str, dict] | None:
    """(body, flat face) a part stands on: the lowest face that looks down."""
    rows = [(reference, flat) for reference, mesh in bodies for flat in _flats(_shape(mesh)) if flat['normal'][2] < -1 + 1e-6]
    return min(rows, key=lambda row: (round(row[1]['centre'][2], 6), -row[1]['area'])) if rows else None


def pick(point, way=None) -> str:
    return 'Pick(' + ', '.join(f'{value + 0.0:.9g}' for value in [*point, *(way or [])]) + ')'


def _numbers(value, what):
    if value in (None, '', []):
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(isinstance(item, (int, float)) and math.isfinite(item) for item in value):
        raise ValueError(f'{what} is three numbers [x, y, z]')
    return [float(item) for item in value]


def _taken(source, parent_part, origin) -> bool:
    """Whether that joint origin joins its part to another one already, from either side."""
    from mtstudio.studio.fixed_base import part_behind
    from mtstudio.studio.studio_commands import list_modules
    for row in list_modules(source):
        for name, body in (('parentOrigin', 'parent'), ('origin', 'solid')) if row.get('class') == 'Geometry.Joints.OriginJoint' else ():
            if str(row['bindings'].get(name, '"origin"')).strip().strip('"') == origin and part_behind(source, row['bindings'].get(body)) == parent_part:
                return True
    return False


def standing_parts(root, path, source) -> list[tuple[str, str, dict]]:
    """[(part, reference, mesh)] of every part of the assembly where it stands."""
    from mtstudio.studio.assembly_mates import FASTENERS
    from mtstudio.studio.fixed_base import _record
    from mtstudio.studio.studio_commands import standing_body
    out = []
    for row in _record(source)['components']:
        if FASTENERS.match(row['class']):
            continue
        try:
            reference, kind = standing_body(root, source, row['name'])
            out += [(row['name'], ref, mesh) for ref, mesh in bodies_of(root, path, source, reference, kind)]
        except Exception:       # noqa: BLE001 - a part that does not build offers nothing to fit on
            continue
    return out


def matches(root, path, source, names: set[str]) -> list[dict]:
    """Where the assembly has a free joint origin of one of these names: [{part, reference, origin, position, direction}]."""
    return [{'part': part, 'reference': reference, 'origin': port['name'], 'position': port['position'], 'direction': port['direction']}
            for part, reference, mesh in standing_parts(root, path, source) for port in origins_of(mesh)
            if port['name'] in names and not _taken(source, part, port['name'])] if names else []


def _insert_alone(root, source, params):
    from mtstudio.studio.studio_commands import insert_module
    given = {key: params[key] for key in ('class', 'configuration', 'name', 'bindings') if params.get(key) not in (None, '')}
    return insert_module(root, source, {**given, 'expose': True, 'separate': True})


def fits(root, payload: dict) -> dict:
    """component.fits: the joint origins a class brings and the free ones of the same name in the assembly."""
    params, source, path = payload.get('params') or {}, payload['source'], payload['source_path']
    changed, _, extra = _insert_alone(root, source, params)
    shown = _outputs_of(root, changed, extra['name'])
    bodies = bodies_of(root, path, changed, f"{extra['name']}.{shown['name']}", shown['type'])
    names = [port['name'] for _, mesh in bodies for port in origins_of(mesh)]
    return {'class': params['class'], 'origins': names, 'matches': matches(root, path, source, set(names))}


def snap(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    path, entity = str(params.get('source_path') or ''), 'edge' if params.get('entity') == 'edge' else 'face'
    at, way = _numbers(params.get('at'), 'at'), _numbers(params.get('way'), 'way')
    changed, _, extra = _insert_alone(root, source, params)
    name = extra['name']
    shown = _outputs_of(root, changed, name)
    own = f"{name}.{shown['name']}"
    bodies = bodies_of(root, path, changed, own, shown['type'])
    short = str(params['class']).rsplit('.', 1)[-1]
    mine = [(reference, port) for reference, mesh in bodies for port in origins_of(mesh)]

    def mated(cls, bindings, words):
        done, _, made = sc.insert_module(root, changed, {'class': cls, 'separate': True, 'framePicks': path, 'bindings': bindings})
        return done, f'Put in {name} ({short}): {words}', {'name': name, 'mate': made['name'], 'how': cls.rsplit('.', 1)[-1]}

    parent = str(params.get('parent') or '').strip()
    if parent and not re.fullmatch(r'[A-Za-z_]\w*\.[A-Za-z_]\w*(?:\[\d+\])?', parent):
        parent = sc._standing_reference(root, source, parent)
    from mtstudio.studio.fixed_base import part_behind
    clicked = part_behind(source, parent) if parent else None
    free = matches(root, path, source, {port['name'] for _, port in mine})      # 1. the same name on a part of the assembly
    here = [row for row in free if row['part'] == clicked] if clicked else free if at is None else []
    if at is not None and len(here) > 1:
        here = sorted(here, key=lambda row: math.dist(row['position'], at))[:1]
    if len(here) == 1:
        reference, port = next(row for row in mine if row[1]['name'] == here[0]['origin'])
        return mated('Geometry.Joints.OriginJoint', {'solid': reference, 'origin': f'"{port["name"]}"', 'parent': here[0]['reference'], 'parentOrigin': f'"{port["name"]}"'},
                     f'its {port["name"]} is on the {port["name"]} of {here[0]["part"]}')
    if at is None:
        if len(here) > 1:
            raise ValueError(f'{short} fits in {len(here)} places ({", ".join(row["part"] + "." + row["origin"] for row in here)}): click the part it goes on')
        raise ValueError(f'Click where {short} goes: ' + (f'no part has a free joint origin called {" or ".join(port["name"] for _, port in mine)}' if mine else 'it has no joint origin of its own'))
    if not parent:
        done, message, _ = _placed(root, source, params, [a * 1000 for a in at])
        return done, message + '. It is not mated: nothing was clicked to sit on', {'name': name, 'mate': None, 'how': 'placed'}

    target = _shape(bodies_of(root, path, source, parent)[0][1])
    hole = hole_at(target, at, entity)
    def facing(cls, bindings, words, direction, wanted):      # the side the part ends on: the other one when its axis came out the wrong way
        done = mated(cls, bindings, words)
        if _dot(_turned(root, path, done[0], f"{done[2]['mate']}.solid", direction), wanted) < 0:
            done = mated(cls, {**bindings, 'flip': 'true'}, words)
        return done

    if mine:      # 2. its own joint origin onto what was clicked
        reference, port = mine[0]
        frame = {'solid': reference, 'parent': parent, 'fromPoint': pick(port['position']), 'fromFrame': '"part"',
                 **{key: f'{value:.6g}' for key, value in zip(('fromNx', 'fromNy', 'fromNz'), port['direction'])}}
        also = f'. Its other joint origins are {", ".join(row["name"] for _, row in mine[1:])}' if len(mine) > 1 else ''
        if hole:
            return facing('Geometry.Assembly.MateSolid', {**frame, 'toPoint': pick(hole['rim']['on'], hole['way']), 'toEntity': '"edge"'},
                          f'its {port["name"]} is on the hole of {clicked or parent}{also}', port['direction'], hole['way'])
        if way and entity == 'face' and _flat_there(target, at):
            return facing('Geometry.Assembly.MateSolid', {**frame, 'toPoint': pick(at, way), 'toEntity': '"face"'}, f'its {port["name"]} is on the face of {clicked or parent}{also}',
                          port['direction'], way)
    if hole:      # 3. a round part into the hole
        for reference, mesh in bodies:
            seat = seat_rim(_shape(mesh), hole['radius'])
            if seat:
                rim, face, headed = seat
                end = None if headed else hole['end']      # a plain pin goes in as far as the hole does: its lower end at the other end of the hole
                to, out = (end[0], end[1]['normal']) if end else (hole['rim'], hole['way'])
                text = {'solid': reference, 'parent': parent, 'kind': '"insert"', 'fromEntity': '"edge"', 'toEntity': '"edge"',
                        'fromPoint': pick(rim['on'], face['normal']), 'fromFrame': '"part"', 'toPoint': pick(to['on'], out)}
                into = [-value for value in hole['way']]      # its shank goes in there; the mate alone takes the smaller turn
                return facing('Geometry.Joints.Constrain', text, f'in the {2000 * hole["radius"]:.4g} mm hole of {clicked or parent}', face['normal'], into)
        at, way, entity = hole['rim']['centre'], hole['way'], 'hole'      # not round, or too wide: it sits on the hole's mouth
    flat = lowest_flat(bodies)
    under = hole['face'] if entity == 'hole' else _flat_there(target, at)
    if flat is None or under is None:
        done, message, _ = _placed(root, source, params, [a * 1000 for a in at])
        why = f'{short} has no flat face underneath' if flat is None else 'that face is not flat'
        return done, f'{message}. It is not mated: {why}', {'name': name, 'mate': None, 'how': 'placed'}
    return _sit(root, path, source, params, name, own, flat, parent, at, under, clicked or parent, short)


def _turned(root, path, source, reference, way):
    """A direction of a part as its mate leaves it."""
    from mtstudio.kernel.geometry_mechanism import _apply_vector, moves_of
    return _apply_vector(moves_of({'build': bodies_of(root, path, source, reference)[0][1]['build']})[0], way)


def _flat_there(shape, at) -> dict | None:
    """The flat face of the shape the point lies on."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*at)).Vertex()
    flats = _flats(shape)
    near = [(BRepExtrema_DistShapeShape(vertex, flat['face']).Value(), index) for index, flat in enumerate(flats)]
    best = min(near, default=None)
    return flats[best[1]] if best and best[0] < 1e-4 else None


def _placed(root, source, params, millimetres):
    from mtstudio.studio.studio_commands import insert_module
    given = {key: params[key] for key in ('class', 'configuration', 'name', 'bindings') if params.get(key) not in (None, '')}
    place = {key: f'{round(value, 4) + 0.0:g} mm' for key, value in zip(('dx', 'dy', 'dz'), millimetres)}
    changed, _, extra = insert_module(root, source, {**given, 'expose': True, 'separate': True, 'placement': place})
    where = ', '.join(f'{value:.4g}' for value in millimetres)
    return changed, f"Put in {extra['name']} ({str(params['class']).rsplit('.', 1)[-1]}) at {where} mm", extra


def _sit(root, path, source, params, name, own, flat, parent, at, under, part, short):
    """4. the part's lowest flat face on the face clicked, its middle at the click. The place is worked out so that the mate, which only turns the part
    and lifts it onto the face, leaves it there."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.kernel.geometry_mechanism import _apply_point, solve_constraint
    reference, face = flat
    a = {'kind': 'plane', 'p': face['on'], 'd': face['normal'], 'c': face['centre']}
    b = {'kind': 'plane', 'p': under['on'], 'd': under['normal'], 'c': under['centre']}
    turn = solve_constraint(a, b, 'coincident', 0.0, 0.0, False)
    from OCP.gp import gp_Vec
    off = gp_Vec(*[p - q for p, q in zip(at, _apply_point(turn, face['centre']))])      # the mate turns the part about the face where the place has put it, so the place is the way left to go
    changed, _, extra = _placed(root, source, {**params, 'name': name}, [off.X() * 1000, off.Y() * 1000, off.Z() * 1000])
    shift = [off.X(), off.Y(), off.Z()]
    # the place the part has is nothing to the face's name and its own coordinates: in_own_frames takes it out of the pick again
    here = [round(round(value * 1000, 4) / 1000, 9) for value in shift]
    done, _, made = sc.insert_module(root, changed, {'class': 'Geometry.Joints.Constrain', 'separate': True, 'framePicks': path, 'bindings': {
        'solid': reference, 'parent': parent, 'fromPoint': pick([p + s for p, s in zip(face['on'], here)], face['normal']), 'toPoint': pick(under['on'] if math.dist(at, under['on']) < 1e-9 else at, under['normal'])}})
    return done, f'Put in {name} ({short}): it sits on {part} at the click', {'name': name, 'mate': made['name'], 'how': 'Constrain'}


READ_COMMANDS = {'component.fits': ('How a part fits an assembly: its joint origins, and the free ones of the same name on the parts already in', 'class; configuration?', fits)}
EDIT_COMMANDS = {'component.snap': ('Put a part in at a click, mated: its joint origin onto one of the same name, a hole or a face; a round part into the hole clicked; else its lowest '
                                    'face onto the face clicked', 'class; configuration?; name?; at?: [x, y, z] (m); way?: [nx, ny, nz]; parent?: the body clicked (module.port); entity?: face | edge', snap)}
