"""A fitted pipeline: a route cut into its straight pieces and its bends (the elbows), a tee, the line list and the piping component file.

`pipe_piece` returns one piece of a route: piece `index` of the straights (0 .. bends) or of the bends (0 .. bends - 1). The straight pieces are cut node to node
less the fittings' take-out: between one bend's end and the next one's start, so their cut lengths already allow for the elbows. `PipeFittings` (a composite)
loops over them. `pipe_tee` is a tee at a point on a header, with a branch of its own size, and cuts the header it is given (geometry_pipe_header); the branch table in the spec pack says which size pairs a tee may join.
`line_list` groups the runs and pieces by line tag; `pcf` writes them as an ISOGEN piping component file (a starting point: check it in the isometric tool)."""
from __future__ import annotations

import csv
import io
import math
import re

from mtstudio.kernel.geometry_pipes import _curve_points, _sized, _unit


def _annulus_sweep(spine_pieces, start_direction, origin, od, wall):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
    spine = BRepBuilderAPI_MakeWire()
    for piece in spine_pieces:
        if piece[0] == 'line':
            spine.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*piece[1]), gp_Pnt(*piece[2])).Edge())
        else:
            spine.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*piece[1]), gp_Pnt(*piece[2]), gp_Pnt(*piece[3])).Value()).Edge())
    here = gp_Pnt(*origin)
    outer = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(here, gp_Dir(*start_direction)), od / 2)).Edge()).Wire()
    face = BRepBuilderAPI_MakeFace(outer)
    if wall > 0:
        inner = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(here, gp_Dir(*[-c for c in start_direction])), od / 2 - wall)).Edge()).Wire()
        face.Add(inner)
    return BRepOffsetAPI_MakePipe(spine.Wire(), face.Face()).Shape()


def _tangent(piece):
    if piece[0] == 'line':
        return _unit([b - a for a, b in zip(piece[1], piece[2])])
    # an arc through a, m, b: its tangent at a is perpendicular to the radius there, in the arc's plane, turned toward m
    a, m, c = piece[1], piece[2], piece[3]
    u, v = [p - q for p, q in zip(m, a)], [p - q for p, q in zip(c, a)]
    normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    nn = sum(x * x for x in normal)
    uu, vv, uv = sum(x * x for x in u), sum(x * x for x in v), sum(x * y for x, y in zip(u, v))
    # the circle's centre from the chord midpoints: a + s u + t v with both perpendicular-bisector conditions
    det = uu * vv - uv * uv
    s_, t_ = (vv * (uu - uv)) / (2 * det), (uu * (vv - uv)) / (2 * det)
    centre = [a[k] + s_ * u[k] + t_ * v[k] for k in range(3)]
    radial = [a[k] - centre[k] for k in range(3)]
    tangent = [normal[1] * radial[2] - normal[2] * radial[1], normal[2] * radial[0] - normal[0] * radial[2], normal[0] * radial[1] - normal[1] * radial[0]]
    tangent = _unit(tangent)
    return tangent if sum(x * y for x, y in zip(tangent, u)) > 0 else [-x for x in tangent]


def _layout_of(raw):
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_tube import layout
    raw, row = _sized(raw)
    points = _curve_points(raw['route'])
    od = _num(raw['outsideDiameter'], 'outsideDiameter', positive=True)
    wall = _num(raw.get('wall', 0.0), 'wall', nonnegative=True)
    if not float(raw.get('radius') or 0):
        raise ValueError('Pieces need a bend radius: give radius, or a standard and size')
    radius = _num(raw['radius'], 'radius', positive=True)
    pieces, bends, last = layout(points, radius)
    return raw, row, points, od, wall, radius, pieces, bends


def pipe_piece(raw):
    """Piece `index` of a fitted route: kind straight (a cut length of pipe) or bend (an elbow, a true torus segment of the bend radius)."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material
    typed = float(raw.get('minBendRadius') or 0)
    raw, row, points, od, wall, radius, pieces, bends = _layout_of(raw)
    spec = (raw['route'].get('spec') if isinstance(raw['route'], dict) else None) or {}
    kind = str(raw.get('piece') or 'straight').strip().lower()
    if kind not in ('straight', 'bend'):
        raise ValueError('piece must be straight or bend')
    index = int(raw.get('index') or 0)
    lines = [p for p in pieces if p[0] == 'line']
    arcs = [p for p in pieces if p[0] == 'arc']
    chosen = lines if kind == 'straight' else arcs
    if not 0 <= index < len(chosen):
        raise ValueError(f'This route has {len(lines)} straights and {len(arcs)} bends: there is no {kind} {index}')
    piece = chosen[index]
    start = piece[1]
    solid = native_solid({'op': 'pipe_piece', 'piece': piece, 'direction': _tangent(piece), 'od': od, 'wall': wall})
    line = str(raw.get('line') or '').strip()
    props = {'Run': 'pipe', 'Piece': f'{kind} {index + 1}'}
    if kind == 'straight':
        length = math.dist(piece[1], piece[2])
        props.update({'Stock': f'Pipe {od * 1000:g} x {wall * 1000:g}', 'Cut length': f'{length * 1000:.1f} mm', 'Stock length': '6000 mm', 'Kerf': '3 mm'})
    else:
        angle = bends[index]['angle']
        props.update({'Part number': f'ELBOW {math.degrees(angle):.0f} {od * 1000:g}x{wall * 1000:g} R{radius * 1000:g}', 'Description': f'Elbow {math.degrees(angle):.0f} degrees, radius {radius * 1000:g} mm{cut_elbow(angle)}',
                      'Standard': spec.get('elbowStandard') or 'butt-weld elbow'})
    if line:
        props['Line'] = line
    solid['properties'] = props
    material = str(raw.get('material') or '').strip()
    solid = op_assign_material({'solid': solid, 'material': material}) if material else solid
    solid['pipe_part'] = {'kind': kind, 'start': list(piece[1]), 'end': list(piece[-1]), 'outsideDiameter': od, 'wall': wall, 'line': line, 'size': str(raw.get('size') or '')}
    if kind == 'bend':
        solid['pipe_part'].update({'angle': bends[index]['angle'], 'radius': radius, 'position': _crossing(piece, bends[index]['angle'], radius)})
    if kind == 'straight' and index == 0:   # the first straight carries the whole route's record, so the route check sees the ends; it is partial for clearance
        from mtstudio.kernel.geometry_pipes import _of_route, _record
        solid['run'] = _record('pipe', points, [b['radius'] for b in bends], od, wall, line, typed or min(od, radius), pieces, bends,      # elbows are bought, not bent: the rule of the bender is not theirs
                               {'partial': True, 'size': str(raw.get('size') or ''), **_of_route(raw['route'])})
    return solid


ELBOWS = (45.0, 90.0)
CLOSE = 1.0      # degrees


def cut_elbow(angle):
    """What to say of an elbow that is not sold as it is: '' for 45 and 90 degrees, within a degree."""
    turn = math.degrees(angle)
    if any(abs(turn - sold) <= CLOSE for sold in ELBOWS):
        return ''
    return ', cut from a 90 degree elbow' if turn < 90 else ', a special: more than 90 degrees'


def _crossing(arc, angle, radius):
    """Where the two straights beside a bend cross: the elbow's centre point (audit TR-111). `arc` is ('arc', start, middle, end)."""
    chord = [(a + b) / 2 for a, b in zip(arc[1], arc[3])]
    out = _unit([m - c for m, c in zip(arc[2], chord)])
    reach = radius * (1 / math.cos(angle / 2) - 1)      # from the middle of the arc, away from the bend's own centre
    return [m + reach * c for m, c in zip(arc[2], out)]


def make_piece(s):
    return _annulus_sweep([tuple(s['piece'])], s['direction'], s['piece'][1], s['od'], s['wall'])


def pipe_tee(raw):
    """A tee at `at` on a header that runs along `headerDirection`, with a branch along `branchDirection` of its own diameter. The sizes pair as the spec pack's
    branch table allows (a branch no bigger than the header)."""
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, op_assign_material
    at = list(_point(raw['at'], 'at'))
    header_axis = _unit([float(raw['headerDx']), float(raw['headerDy']), float(raw['headerDz'])])
    branch = _unit([float(raw['branchDx']), float(raw['branchDy']), float(raw['branchDz'])])
    od, wall = _num(raw['outsideDiameter'], 'outsideDiameter', positive=True), _num(raw.get('wall', 0.0), 'wall', nonnegative=True)
    bod, bwall = _num(raw['branchDiameter'], 'branchDiameter', positive=True), _num(raw.get('branchWall', 0.0), 'branchWall', nonnegative=True)
    if bod > od + 1e-9:
        raise ValueError(f'A branch of {bod * 1000:g} mm cannot come off a header of {od * 1000:g} mm: the branch is larger')
    if abs(sum(a * b for a, b in zip(header_axis, branch))) > 0.2:
        raise ValueError('The branch must leave the header at about a right angle')
    header_length = _num(raw.get('headerLength', 0.0), 'headerLength', nonnegative=True) or 3 * od
    branch_length = _num(raw.get('branchLength', 0.0), 'branchLength', nonnegative=True) or 2 * od
    header, line, olet = list(raw.get('header') or []), '', raw.get('connection') == 'olet' and bool(raw.get('header'))
    if header:      # the pipe it stands on is cut for it: ended at each side of the tee, or drilled for an olet (geometry_pipe_header)
        from mtstudio.kernel.geometry_pipe_header import cut_header
        header, line = cut_header(header, at, header_length / 2 if not olet else 0.6 * bod, {'branch': branch, 'radius': bod / 2 - bwall, 'reach': od} if olet else None)
    solid = native_solid({'op': 'pipe_olet', 'at': at, 'header': header_axis, 'branch': branch, 'od': od, 'bod': bod, 'bwall': bwall, 'bl': branch_length} if olet else
                         {'op': 'pipe_tee', 'at': at, 'header': header_axis, 'branch': branch, 'od': od, 'wall': wall, 'bod': bod, 'bwall': bwall, 'hl': header_length, 'bl': branch_length})
    solid['properties'] = {'Part number': f'TEE {od * 1000:g}x{bod * 1000:g}', 'Description': 'Equal tee' if abs(od - bod) < 1e-9 else 'Reducing tee', 'Standard': 'butt-weld tee'}
    # its three ports, so runs connect to it
    ends = [('header1', [a - header_length / 2 * h for a, h in zip(at, header_axis)], [-c for c in header_axis], od),
            ('header2', [a + header_length / 2 * h for a, h in zip(at, header_axis)], header_axis, od),
            ('branch', [a + branch_length * b for a, b in zip(at, branch)], branch, bod)]
    solid['ports'] = [{'name': name, 'position': position, 'direction': direction, 'size': size, 'kind': 'pipe', 'standard': '', 'stub': 0.0} for name, position, direction, size in (ends[2:] if olet else ends)]
    if line:
        solid['properties']['Line'] = line
    material = str(raw.get('material') or '').strip()
    solid = op_assign_material({'solid': solid, 'material': material}) if material else solid
    solid['pipe_part'] = {'kind': 'olet' if olet else 'tee', 'start': ends[0][1], 'end': ends[1][1], 'position': at, 'branch': ends[2][1], 'outsideDiameter': od, 'wall': wall,
                          'branchDiameter': bod, 'line': line, 'size': str(raw.get('size') or ''), 'branchSize': str(raw.get('branchSize') or '')}
    return {'solid': solid, 'header': header}


def make_olet(s):
    """An olet: the stub welded on the outside of the header, shaped to it at the foot."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    at, h, b = s['at'], s['header'], s['branch']
    stub = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*b)), s['bod'] / 2, s['bl']).Shape()
    pipe = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*[a - 2 * s['bod'] * c for a, c in zip(at, h)]), gp_Dir(*h)), s['od'] / 2, 4 * s['bod']).Shape()
    bore = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*b)), s['bod'] / 2 - s['bwall'], s['bl'] + 1e-4).Shape()
    return _single_solid(_boolean_shape('difference', _boolean_shape('difference', stub, pipe), bore), 'olet')


def make_tee(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid

    def cylinder(origin, direction, radius, length):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*origin), gp_Dir(*direction)), radius, length).Shape()
    at, h, b = s['at'], s['header'], s['branch']
    h0 = [a - s['hl'] / 2 * c for a, c in zip(at, h)]
    outer = _boolean_shape('union', cylinder(h0, h, s['od'] / 2, s['hl']), cylinder(at, b, s['bod'] / 2, s['bl']))
    if s['wall'] > 0:
        bore = _boolean_shape('union', cylinder([x - 1e-4 * c for x, c in zip(h0, h)], h, s['od'] / 2 - s['wall'], s['hl'] + 2e-4),
                              cylinder(at, b, s['bod'] / 2 - s['bwall'], s['bl'] + 1e-4))
        outer = _boolean_shape('difference', outer, bore)
    return _single_solid(outer, 'tee')


# ---------------------------------------------------------------- outputs
def _label(mesh, index):
    return str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')


FITTING = re.compile(r'^(TEE|REDUCING TEE|OLET|FLANGE|REDUCER|CAP|ELBOW)\b')
SAME_PLACE = 1e-3      # metres: two pipe ends that meet


def _touching(part):
    """Where a piece of piping meets the next ones, and its middle (the bolts of a joint stand round the middle of its gasket)."""
    if not isinstance(part, dict):
        return []
    places = [part[key] for key in ('start', 'end') if part.get(key)]
    middle = [[(a + b) / 2 for a, b in zip(*places)]] if len(places) == 2 and part['kind'] in ('gasket', 'valve') else []
    return [*places, *middle, *([part['position']] if part.get('position') and part['kind'] in ('bolt', 'support', 'coupling') else [])]


def line_tags(meshes):
    """{index: line tag} of every piece of piping: pipes, the pieces of a fitted line, and the fittings. A fitting with no tag of its own takes the tag of the
    line it stands on: the one its header or pipe end meets first (audit TR-110: tees and flanges were left out of the line list)."""
    tags, loose = {}, []
    ends = []       # (position, tag)
    stretches = []  # (a, b, tag): the centre lines, for a tee put on a pipe that was not cut for it
    for index, mesh in enumerate(meshes):
        props, run, part = mesh.get('properties') or {}, mesh.get('run'), mesh.get('pipe_part')
        tag = str(props.get('Line') or '')
        if isinstance(run, dict) and run.get('kind') in ('pipe', 'tube', 'hose'):
            tag = tag or str(run.get('line') or '')
            stretches += [(a, b, tag) for a, b in zip(run['points'], run['points'][1:])]
            if not run.get('partial'):
                ends += [(run['start'], tag), (run['end'], tag)]
        pipe = props.get('Run') or 'Line' in props or isinstance(run, dict) and run.get('kind') in ('pipe', 'tube', 'hose')
        if isinstance(part, dict):
            ends += [(place, tag) for place in _touching(part) if tag]
        if tag or pipe:
            tags[index] = tag
            ends += [(port['position'], tag) for port in mesh.get('ports') or [] if tag]
        elif isinstance(part, dict) or FITTING.match(str(props.get('Part number') or '')):
            loose.append(index)
            tags[index] = ''

    def reached(place):
        for position, tag in ends:
            if tag and math.dist(place, position) < SAME_PLACE:
                return tag
        for a, b, tag in stretches:
            if tag:
                d = _unit([q - p for p, q in zip(a, b)])
                t = sum((x - p) * c for x, p, c in zip(place, a, d))
                if -SAME_PLACE <= t <= math.dist(a, b) + SAME_PLACE and math.dist(place, [p + t * c for p, c in zip(a, d)]) < SAME_PLACE:
                    return tag
        return ''
    while loose:      # a cap on a reducer on a pipe: one after the other
        found = None
        for index in loose:
            ports = [port['position'] for port in meshes[index].get('ports') or []] + _touching(meshes[index].get('pipe_part'))      # in order: a tee's header ends come before its branch
            tag = next((tag for tag in map(reached, ports) if tag), '')
            if tag:
                found = index, tag, ports
                break
        if found is None:
            break
        index, tag, ports = found
        loose.remove(index)
        tags[index] = tag
        ends += [(position, tag) for position in ports]
    return tags


def line_list(meshes):
    """CSV: one row per line tag: pipes, pieces and fittings, size, length of pipe (a bent pipe's developed length, every straight of a fitted line), bends, mass (from
    the volume and the material's density), fittings by part number. What no line reaches is in the row (untagged)."""
    lines = {}
    for index, tag in line_tags(meshes).items():
        mesh = meshes[index]
        props = mesh.get('properties') or {}
        row = lines.setdefault(tag or '(untagged)', {'items': 0, 'length': 0.0, 'bends': 0, 'mass': 0.0, 'sizes': set(), 'fittings': {}})
        row['items'] += 1
        run = mesh.get('run') if isinstance(mesh.get('run'), dict) else None
        part = mesh.get('pipe_part') if isinstance(mesh.get('pipe_part'), dict) else None
        if run and not run.get('partial'):
            row['length'] += run['length']
            row['bends'] += run['bends']
        elif props.get('Cut length'):
            row['length'] += float(str(props['Cut length']).split()[0]) / 1000
        if props.get('Piece', '').startswith('bend'):
            row['bends'] += 1
        if run or (part and part['kind'] in ('straight', 'bend')):
            row['sizes'].add(f"{(run or part)['outsideDiameter'] * 1000:g}x{(run or part)['wall'] * 1000:g}")
        if mesh.get('density') and mesh.get('volume'):
            row['mass'] += mesh['volume'] * mesh['density']
        if props.get('Part number'):
            row['fittings'][props['Part number']] = row['fittings'].get(props['Part number'], 0) + 1
    if not any(isinstance(mesh.get('run'), dict) or (mesh.get('properties') or {}).get('Run') or 'Line' in (mesh.get('properties') or {}) for mesh in meshes):
        raise ValueError('The model has no pipe runs or pieces: add Pipes > Pipe run or Pipe fittings')
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['line', 'items', 'size_mm', 'length_mm', 'bends', 'mass_kg', 'fittings'])
    for tag, row in sorted(lines.items()):
        writer.writerow([tag, row['items'], ' / '.join(sorted(row['sizes'])), f"{row['length'] * 1000:.1f}", row['bends'], f"{row['mass']:.3f}",
                         '; '.join(f'{n} x {name}' for name, n in sorted(row['fittings'].items()))])
    return out.getvalue().encode('utf-8')


def pcf(meshes):
    """The piping component file with every fitting, weld and bolt (geometry_pipe_outputs)."""
    from mtstudio.kernel.geometry_pipe_outputs import pcf as written
    return written(meshes)
