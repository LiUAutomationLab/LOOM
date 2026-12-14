"""A fitted pipeline: a route cut into its straight pieces and its bends (the elbows), a tee, the line list and the piping component file.

`pipe_piece` returns one piece of a route: piece `index` of the straights (0 .. bends) or of the bends (0 .. bends - 1). The straight pieces are cut node to node
less the fittings' take-out: between one bend's end and the next one's start, so their cut lengths already allow for the elbows. `PipeFittings` (a composite)
loops over them. `pipe_tee` is a tee at a point on a header, with a branch of its own size; the branch table in the spec pack says which size pairs a tee may join.
`line_list` groups the runs and pieces by line tag; `pcf` writes them as an ISOGEN piping component file (a starting point: check it in the isometric tool)."""
from __future__ import annotations

import csv
import io
import math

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
    raw, row, points, od, wall, radius, pieces, bends = _layout_of(raw)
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
        props.update({'Part number': f'ELBOW {math.degrees(angle):.0f} {od * 1000:g}x{wall * 1000:g} R{radius * 1000:g}', 'Description': f'Elbow {math.degrees(angle):.0f} degrees',
                      'Standard': 'butt-weld elbow'})
    if line:
        props['Line'] = line
    solid['properties'] = props
    material = str(raw.get('material') or '').strip()
    solid = op_assign_material({'solid': solid, 'material': material}) if material else solid
    if kind == 'straight' and index == 0:   # the first straight carries the whole route's record, so the route check sees the ends; it is partial for clearance
        from mtstudio.kernel.geometry_pipes import _record
        solid['run'] = _record('pipe', points, [b['radius'] for b in bends], od, wall, line, float(raw.get('minBendRadius') or od), pieces, bends, {'partial': True})
    return solid


def make_piece(s):
    return _annulus_sweep([tuple(s['piece'])], s['direction'], s['piece'][1], s['od'], s['wall'])


def pipe_tee(raw):
    """A tee at `at` on a header that runs along `headerDirection`, with a branch along `branchDirection` of its own diameter. The sizes pair as the spec pack's
    branch table allows (a branch no bigger than the header)."""
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, op_assign_material
    at = list(_point(raw['at'], 'at'))
    header = _unit([float(raw['headerDx']), float(raw['headerDy']), float(raw['headerDz'])])
    branch = _unit([float(raw['branchDx']), float(raw['branchDy']), float(raw['branchDz'])])
    od, wall = _num(raw['outsideDiameter'], 'outsideDiameter', positive=True), _num(raw.get('wall', 0.0), 'wall', nonnegative=True)
    bod, bwall = _num(raw['branchDiameter'], 'branchDiameter', positive=True), _num(raw.get('branchWall', 0.0), 'branchWall', nonnegative=True)
    if bod > od + 1e-9:
        raise ValueError(f'A branch of {bod * 1000:g} mm cannot come off a header of {od * 1000:g} mm: the branch is larger')
    if abs(sum(a * b for a, b in zip(header, branch))) > 0.2:
        raise ValueError('The branch must leave the header at about a right angle')
    header_length = _num(raw.get('headerLength', 0.0), 'headerLength', nonnegative=True) or 3 * od
    branch_length = _num(raw.get('branchLength', 0.0), 'branchLength', nonnegative=True) or 2 * od
    solid = native_solid({'op': 'pipe_tee', 'at': at, 'header': header, 'branch': branch, 'od': od, 'wall': wall, 'bod': bod, 'bwall': bwall, 'hl': header_length, 'bl': branch_length})
    solid['properties'] = {'Part number': f'TEE {od * 1000:g}x{bod * 1000:g}', 'Description': 'Equal tee' if abs(od - bod) < 1e-9 else 'Reducing tee', 'Standard': 'butt-weld tee'}
    # its three ports, so runs connect to it
    ends = [('header1', [a - header_length / 2 * h for a, h in zip(at, header)], [-c for c in header], od),
            ('header2', [a + header_length / 2 * h for a, h in zip(at, header)], header, od),
            ('branch', [a + branch_length * b for a, b in zip(at, branch)], branch, bod)]
    solid['ports'] = [{'name': name, 'position': position, 'direction': direction, 'size': size, 'kind': 'pipe', 'standard': '', 'stub': 0.0} for name, position, direction, size in ends]
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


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


def line_list(meshes):
    """CSV: one row per line tag: runs and pieces, size, developed length, bends, mass (from the volume and the material's density), fittings by part number."""
    lines = {}
    for index, mesh in enumerate(meshes):
        props = mesh.get('properties') or {}
        if not props.get('Run') and 'Line' not in props:
            continue
        tag = props.get('Line') or '(untagged)'
        row = lines.setdefault(tag, {'items': 0, 'length': 0.0, 'bends': 0, 'mass': 0.0, 'sizes': set(), 'fittings': {}})
        row['items'] += 1
        run = mesh.get('run') if isinstance(mesh.get('run'), dict) else None
        if run and not run.get('partial'):
            row['length'] += run['length']
            row['bends'] += run['bends']
        if props.get('Cut length') and not run:
            row['length'] += float(str(props['Cut length']).split()[0]) / 1000
        if props.get('Piece', '').startswith('bend'):
            row['bends'] += 1
        if run:
            row['sizes'].add(f"{run['outsideDiameter'] * 1000:g}x{run['wall'] * 1000:g}")
        if mesh.get('density') and mesh.get('volume'):
            row['mass'] += mesh['volume'] * mesh['density']
        if props.get('Part number'):
            row['fittings'][props['Part number']] = row['fittings'].get(props['Part number'], 0) + 1
    if not lines:
        raise ValueError('The model has no pipe runs or pieces: add Pipes > Pipe run or Pipe fittings')
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['line', 'items', 'size_mm', 'length_mm', 'bends', 'mass_kg', 'fittings'])
    for tag, row in sorted(lines.items()):
        writer.writerow([tag, row['items'], ' / '.join(sorted(row['sizes'])), f"{row['length'] * 1000:.1f}", row['bends'], f"{row['mass']:.3f}",
                         '; '.join(f'{n} x {name}' for name, n in sorted(row['fittings'].items()))])
    return out.getvalue().encode('utf-8')


def pcf(meshes):
    """An ISOGEN piping component file (millimetres): per line tag, a PIPE for each straight and an ELBOW for each bend, from the run records. A starting point for an
    isometric tool: check the keys and units against its configuration."""
    from mtstudio.kernel.geometry_tube import layout
    by_line = {}
    for index, mesh in enumerate(meshes):
        run = mesh.get('run')
        if isinstance(run, dict) and run.get('kind') in ('pipe', 'tube', 'hose'):
            by_line.setdefault(run.get('line') or f'LINE-{index + 1}', []).append(run)
    if not by_line:
        raise ValueError('The model has no pipe runs to write: add Pipes > Pipe run')
    mm = lambda p: ' '.join(f'{c * 1000:.2f}' for c in p)
    out = ['ISOGEN-FILES ISOGEN.FLS', 'UNITS-BORE MM', 'UNITS-CO-ORDS MM', 'UNITS-WEIGHT KGS', 'UNITS-BOLT-DIA MM', 'UNITS-BOLT-LENGTH MM']
    for tag, runs in sorted(by_line.items()):
        out += [f'PIPELINE-REFERENCE {tag}', '    PROJECT-IDENTIFIER MT', '    AREA A1']
        for run in runs:
            bore = f"{run['outsideDiameter'] * 1000:.1f}"
            pieces, bends, _ = layout(run['points'], run['radii'] or run['minBendRadius'] or run['outsideDiameter'])
            arc_index = 0
            for piece in pieces:
                if piece[0] == 'line':
                    out += ['PIPE', f'    END-POINT {mm(piece[1])} {bore}', f'    END-POINT {mm(piece[2])} {bore}', '    ITEM-CODE PIPE']
                else:
                    angle = bends[arc_index]['angle']
                    r = bends[arc_index]['radius']
                    chord_mid = [(a + b) / 2 for a, b in zip(piece[1], piece[3])]
                    to_mid = [m - c for m, c in zip(piece[2], chord_mid)]
                    norm = math.sqrt(sum(c * c for c in to_mid)) or 1.0
                    centre = [m - r * c / norm for m, c in zip(piece[2], to_mid)]
                    out += ['ELBOW', f'    END-POINT {mm(piece[1])} {bore}', f'    END-POINT {mm(piece[3])} {bore}', f'    CENTRE-POINT {mm(centre)}',
                            f'    ANGLE {round(math.degrees(angle) * 100)}', '    SKEY ELBW']
                    arc_index += 1
    return ('\n'.join(out) + '\n').encode('utf-8')
