"""A weldment's geometry on its drawing: member centre lines, centre-to-centre lengths and the angles between members.

A tube frame is made and checked by its centre lines (head angle, seat angle, the length of each tube between the nodes where the
centre lines meet), not by the outside of the welded body. RoadBike drawings, findings F42: the engine dimensioned the outside only.

The members are the bodies with a tube `Stock` and no bends: each one's axis is the axis of its largest cylindrical face, its ends
the extent of the body along that axis. A member square to the view (the bottom bracket shell in a side view) is a node point.
"""
import math

ARC_RADII = (16.0, 24.0, 32.0)      # paper mm: arcs of angles at one node step out so their texts do not sit on each other
LENGTH_OFFSET = 14.0                # paper mm from the centre line to a centre-to-centre length
NODE_REACH = 0.18                   # a centre-line crossing up to this fraction of a member's length past its end is still a node
CENTRE_OVERRUN = 6.0                # paper mm a centre line runs past the member's ends (ISO 128-20 chain line)


def is_weldment(meshes):
    """True for a welded part: it has weld beads and nearly all of its other bodies are cut from stock."""
    bodies = [m for m in meshes if 'Weld size' not in (m.get('properties') or {})]
    welds = len(meshes) - len(bodies)
    stocked = sum(1 for m in bodies if (m.get('properties') or {}).get('Stock'))
    return welds > 0 and bodies and stocked >= 0.8 * len(bodies)


def member_axes(meshes):
    """[(name, p0, p1, diameter m)] for each straight tube member (its centre line from end to end, outside diameter) and for each
    plate's biggest hole (a dropout's axle hole: its axis through the plate, hole diameter); [(name, 'bent', [points], diameter)] for
    each bent tube (its centre line through the corners it was bent round: the virtual sharps of its bend table)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.TopAbs import TopAbs_FACE, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.geometry_kernel import shape_of
    members = []
    for mesh in meshes:
        props = mesh.get('properties') or {}
        stock = str(props.get('Stock') or '')
        plate = stock.startswith('PL')
        if props.get('Tube bends') and 'Weld size' not in props:
            bent = _bent_points(mesh.get('build'))
            if bent:
                members.append((props.get('Name') or mesh.get('label') or 'member', 'bent', bent[0], bent[1]))
            continue
        if not (stock.startswith('Tube') or plate) or 'Weld size' in props:
            continue
        try:
            shape = shape_of(mesh)
        except Exception:
            continue
        best, best_area = None, 0.0
        explorer = TopExp_Explorer(shape, TopAbs_FACE)
        while explorer.More():
            face = TopoDS.Face(explorer.Current())
            surface = BRepAdaptor_Surface(face)
            if surface.GetType() == GeomAbs_Cylinder and plate:      # a plate: its biggest hole (a concave cylinder)
                cylinder = surface.Cylinder()
                if (best is None or cylinder.Radius() > best[1]) and _concave(face, surface, cylinder) and cylinder.Radius() >= 0.003:
                    best = (cylinder.Axis(), cylinder.Radius())
            elif surface.GetType() == GeomAbs_Cylinder:
                props_area = GProp_GProps()
                BRepGProp.SurfaceProperties_s(face, props_area)
                if props_area.Mass() > best_area:
                    cylinder = surface.Cylinder()
                    best, best_area = (cylinder.Axis(), cylinder.Radius()), props_area.Mass()
            explorer.Next()
        if best is None:
            continue
        axis, radius = best
        o = axis.Location()
        d = axis.Direction()
        origin, direction = (o.X(), o.Y(), o.Z()), (d.X(), d.Y(), d.Z())
        ts = []
        explorer = TopExp_Explorer(shape, TopAbs_VERTEX)
        while explorer.More():
            p = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
            ts.append(sum((c - origin[i]) * direction[i] for i, c in enumerate((p.X(), p.Y(), p.Z()))))
            explorer.Next()
        if not ts:
            continue
        lo, hi = min(ts), max(ts)
        point = lambda t: tuple(origin[i] + direction[i] * t for i in range(3))
        name = props.get('Name') or mesh.get('label') or 'member'
        members.append((f'{name} hole' if plate else name, point(lo), point(hi), 2 * radius))
    return members


def _bent_points(spec, frame=None):
    """(corner points, diameter) of the bent tube in a build tree, moved as the tree moves it; None when there is none. A coped tube
    is the target of a difference: the tube is its first operand."""
    from mtstudio.kernel.drawing_features import _Frame
    frame = frame or _Frame()
    if not isinstance(spec, dict):
        return None
    op = spec.get('op')
    if op == 'bent_tube':
        return [frame.point(p) for p in spec['points']], float(spec['diameter'])
    if op == 'boolean':
        return _bent_points(spec.get('a'), frame)
    if op == 'transform' and spec.get('kind') in ('translate', 'rotate', 'frame', 'place', 'mate'):
        return _bent_points(spec.get('base'), frame.then(spec))
    for key in ('base', 'solid', 'target'):
        if isinstance(spec.get(key), dict):
            found = _bent_points(spec[key], frame)
            if found:
                return found
    return None


def end_cuts(members):
    """{member name: 'cope 73.0° to Head tube / square'}: how each end of each straight member is cut, read from the centre lines. An
    end that lies on another member's centre line (within that tube's radius plus this one's) is coped onto it at the angle between
    the two axes; any other end is square. A bent member's ends use its first and last legs."""
    lines = []
    for member in members:
        if member[1] == 'bent':
            name, _, points, diameter = member
            lines.append((name, points[0], points[1], diameter, 'first'))
            lines.append((name, points[-2], points[-1], diameter, 'last'))
        else:
            name, p0, p1, diameter = member
            if not name.endswith(' hole'):
                lines.append((name, p0, p1, diameter, 'both'))
    sub = lambda a, b: tuple(a[i] - b[i] for i in range(3))
    dot = lambda a, b: sum(a[i] * b[i] for i in range(3))
    cuts = {}
    for name, p0, p1, diameter, which in lines:
        axis = sub(p1, p0)
        length = math.sqrt(dot(axis, axis))
        if length < 1e-9:
            continue
        axis = tuple(c / length for c in axis)
        ends = {'both': (p0, p1), 'first': (p0,), 'last': (p1,)}[which]
        for end in ends:
            at_start = end is p0
            best = None
            for other, q0, q1, other_diameter, _ in lines:
                if other == name:
                    continue
                w = sub(q1, q0)
                span = math.sqrt(dot(w, w))
                if span < 1e-9:
                    continue
                u = tuple(c / span for c in w)
                c = dot(axis, u)
                if abs(c) > 0.999:            # parallel: they do not meet at an angle
                    continue
                r = sub(q0, p0)               # the node: where the two centre lines pass closest
                mine = (dot(r, axis) - c * dot(r, u)) / (1 - c * c)
                theirs = (c * dot(r, axis) - dot(r, u)) / (1 - c * c)
                a = tuple(p0[i] + axis[i] * mine for i in range(3))
                b = tuple(q0[i] + u[i] * theirs for i in range(3))
                if math.sqrt(dot(sub(a, b), sub(a, b))) > (diameter + other_diameter) / 2:
                    continue                  # the centre lines pass apart: the tubes do not meet
                sine = math.sqrt(1 - c * c)
                reach = (diameter + other_diameter) / (2 * sine) + 0.005
                if abs(mine - (0.0 if at_start else length)) > reach:
                    continue                  # the node is not at this end
                # this end is coped onto the other when this member ends at the node and the other passes through it (the down tube
                # ends at the head tube; the head tube runs on past the node, so its own end there is cut square)
                ends_here = mine < 0.25 * diameter if at_start else mine > length - 0.25 * diameter
                passes = 0.25 * other_diameter <= theirs <= span - 0.25 * other_diameter
                if ends_here and passes:
                    gap = math.sqrt(dot(sub(end, b), sub(end, b)))
                    angle = math.degrees(math.acos(min(1.0, abs(c))))
                    if best is None or gap < best[0]:
                        best = (gap, other, angle)
            text = f'cope {best[2]:.1f}° to {best[1]}' if best else 'square'
            cuts.setdefault(name, []).append(text)
    return {name: ' / '.join(texts) for name, texts in cuts.items()}


def _concave(face, surface, cylinder):
    """True when a cylindrical face is a hole: its outward normal points at the axis."""
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.gp import gp_Pnt, gp_Vec
    u = (surface.FirstUParameter() + surface.LastUParameter()) / 2
    v = (surface.FirstVParameter() + surface.LastVParameter()) / 2
    point, normal = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(u, v, point, normal)
    o, d = cylinder.Axis().Location(), cylinder.Axis().Direction()
    w = (point.X() - o.X(), point.Y() - o.Y(), point.Z() - o.Z())
    t = w[0] * d.X() + w[1] * d.Y() + w[2] * d.Z()
    radial = (w[0] - t * d.X(), w[1] - t * d.Y(), w[2] - t * d.Z())
    return radial[0] * normal.X() + radial[1] * normal.Y() + radial[2] * normal.Z() < 0


def _cross2(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _angle_mark(out, centre, ray_a, ray_b, radius, value, narrow, role, arrowhead):
    """An angle dimension: an arc of `radius` paper mm from ray a to ray b (unit vectors from `centre`), arrows and the value."""
    start = math.atan2(ray_a[1], ray_a[0])
    sweep = math.atan2(_cross2(ray_a, ray_b), ray_a[0] * ray_b[0] + ray_a[1] * ray_b[1])
    steps = max(6, int(abs(sweep) / math.radians(4)))
    points = [(centre[0] + radius * math.cos(start + sweep * k / steps), centre[1] + radius * math.sin(start + sweep * k / steps))
              for k in range(steps + 1)]
    out.polyline(points, narrow, 'dimension', role)
    turn = 1 if sweep > 0 else -1          # tangent directions at the two ends, pointing out of the arc
    a0, a1 = start, start + sweep
    arrowhead(out, points[0], (turn * math.sin(a0), -turn * math.cos(a0)), role)
    arrowhead(out, points[-1], (-turn * math.sin(a1), turn * math.cos(a1)), role)
    middle = start + sweep / 2
    text_at = (centre[0] + (radius + 4.0) * math.cos(middle), centre[1] + (radius + 4.0) * math.sin(middle) - 1.2)
    out.text(text_at, f'{value:.1f}°', 3.5, 'dimension', role, anchor='middle')


def draw_geometry(out, frame, members, narrow, linear_dimension, arrowhead):
    """Centre lines, nodes, centre-to-centre lengths and angles of `members` on view `frame`. Returns records of what was stated:
    [{'feature', 'quantity', 'status', 'view', 'role'}] (for the redraw report)."""
    n = frame.n
    to_mm = 1000.0 / frame.scale              # paper mm -> model mm
    segments, points = [], []
    role = f'view:{frame.id}:geometry'
    drawn = []
    for member in members:                    # bent members: the centre line through their corners (once for a left/right pair)
        if member[1] != 'bent':
            continue
        paper = [frame.paper(frame.local(p)) for p in member[2]]
        if any(len(paper) == len(other) and all(math.dist(a, b) < 1.0 for a, b in zip(paper, other)) for other in drawn):
            continue
        drawn.append(paper)
        out.polyline(paper, narrow, 'centre', role + ':bent', 'chain')
    for member in members:
        if member[1] == 'bent':
            continue
        name, p0, p1, diameter = member
        d = tuple(p1[i] - p0[i] for i in range(3))
        length = math.sqrt(sum(c * c for c in d))
        if length < 1e-9:
            continue
        along_view = abs(sum(d[i] * n[i] for i in range(3))) / length
        a, b = frame.paper(frame.local(p0)), frame.paper(frame.local(p1))
        if along_view > 0.95:                 # square to the view: its centre is a node
            points.append((name, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
        elif along_view < 0.1:
            segments.append({'name': name, 'a': a, 'b': b, 'diameter': diameter})
    if not segments:
        return []
    for s in segments:                        # the centre lines, a little past each end
        ux, uy = s['b'][0] - s['a'][0], s['b'][1] - s['a'][1]
        length = math.hypot(ux, uy)
        s['u'], s['length'] = (ux / length, uy / length), length
        s['nodes'] = []
        out.line((s['a'][0] - s['u'][0] * CENTRE_OVERRUN, s['a'][1] - s['u'][1] * CENTRE_OVERRUN),
                 (s['b'][0] + s['u'][0] * CENTRE_OVERRUN, s['b'][1] + s['u'][1] * CENTRE_OVERRUN), narrow, 'centre', role, 'chain')
    nodes = []

    def node_at(p):
        for node in nodes:
            if math.dist(node['at'], p) < 2.0:
                return node
        node = {'at': p, 'members': []}
        nodes.append(node)
        return node

    def param(s, p):
        return ((p[0] - s['a'][0]) * s['u'][0] + (p[1] - s['a'][1]) * s['u'][1]) / s['length']

    for i, s in enumerate(segments):
        for t in segments[i + 1:]:
            denominator = _cross2(s['u'], t['u'])
            if abs(denominator) < 0.05:       # parallel members do not meet
                continue
            w = (t['a'][0] - s['a'][0], t['a'][1] - s['a'][1])
            along_s = _cross2(w, t['u']) / denominator
            p = (s['a'][0] + s['u'][0] * along_s, s['a'][1] + s['u'][1] * along_s)
            if -NODE_REACH <= param(s, p) <= 1 + NODE_REACH and -NODE_REACH <= param(t, p) <= 1 + NODE_REACH:
                node = node_at(p)
                for m in (s, t):
                    if m not in node['members']:
                        node['members'].append(m)
    for name, p in points:
        for s in segments:
            off = abs(_cross2((p[0] - s['a'][0], p[1] - s['a'][1]), s['u']))
            if off < max(3.0, s['diameter'] * 1000 / to_mm) and -NODE_REACH <= param(s, p) <= 1 + NODE_REACH:
                node = node_at(p)
                if s not in node['members']:
                    node['members'].append(s)
    records = []
    centroid = (sum(s['a'][0] + s['b'][0] for s in segments) / (2 * len(segments)), sum(s['a'][1] + s['b'][1] for s in segments) / (2 * len(segments)))
    for s in segments:                        # centre-to-centre lengths between the nodes along each member, on its outer side
        stops = sorted({round(param(s, node['at']), 6): node['at'] for node in nodes if s in node['members']}.items())
        if len(stops) < 2:
            continue
        mid = ((s['a'][0] + s['b'][0]) / 2, (s['a'][1] + s['b'][1]) / 2)
        right = (s['u'][1], -s['u'][0])
        outward = (mid[0] - centroid[0]) * right[0] + (mid[1] - centroid[1]) * right[1]
        offset = LENGTH_OFFSET if outward >= 0 else -LENGTH_OFFSET
        for (_, p), (_, q) in zip(stops, stops[1:]):
            value = math.dist(p, q) * to_mm
            if value < 5.0:
                continue
            linear_dimension(out, p, q, offset, value, narrow, role + ':length')
            records.append({'feature': f'{s["name"]} centre line', 'quantity': f'centre to centre {value:.1f} mm', 'status': 'dimensioned',
                            'view': frame.id, 'role': role + ':length'})
    for node in nodes:                        # the angle between each pair of members that meet, measured toward their bodies
        rays = []
        for s in node['members']:
            far = s['b'] if math.dist(s['b'], node['at']) >= math.dist(s['a'], node['at']) else s['a']
            dx, dy = far[0] - node['at'][0], far[1] - node['at'][1]
            length = math.hypot(dx, dy) or 1.0
            rays.append((s, (dx / length, dy / length)))
        k = 0
        for i, (s, ra) in enumerate(rays):
            for t, rb in rays[i + 1:]:
                cosine = max(-1.0, min(1.0, ra[0] * rb[0] + ra[1] * rb[1]))
                value = math.degrees(math.acos(cosine))
                if value < 3.0 or value > 177.0:
                    continue
                _angle_mark(out, node['at'], ra, rb, ARC_RADII[k % len(ARC_RADII)], value, narrow, role + ':angle', arrowhead)
                k += 1
                records.append({'feature': f'{s["name"]} to {t["name"]}', 'quantity': f'angle {value:.1f} deg', 'status': 'dimensioned',
                                'view': frame.id, 'role': role + ':angle'})
    on_members = [node for node in nodes if node['members']]
    for name, p in points:                    # a hole off the members (the rear axle): its distance from the nearest member node
        if any(math.dist(p, node['at']) < 2.0 for node in on_members) or not on_members:
            continue
        if any(math.dist(p, q) < 2.0 for other, q in points[:points.index((name, p))]):
            continue                          # the left and right dropouts' axle holes are one point in a side view
        node = min(on_members, key=lambda n: math.dist(n['at'], p))
        q = node['at']
        value = math.dist(p, q) * to_mm
        linear_dimension(out, q, p, -2 * LENGTH_OFFSET, value, narrow, role + ':length')   # clear of the overall size under the view
        corner = (p[0], q[1])
        records.append({'feature': f'{name} to node', 'quantity': f'centre to centre {value:.1f} mm', 'status': 'dimensioned',
                        'view': frame.id, 'role': role + ':length'})
        drop = abs(p[1] - q[1]) * to_mm
        if drop >= 1.0:                       # the drop (a bike's BB drop): the height between the two centres
            a, b = (corner, p) if p[1] > q[1] else (p, corner)
            out.line(q, corner, narrow, 'centre', role + ':level', 'chain')
            linear_dimension(out, a, b, LENGTH_OFFSET if p[0] < q[0] else -LENGTH_OFFSET, drop, narrow, role + ':drop')
            records.append({'feature': f'{name} to node', 'quantity': f'drop {drop:.1f} mm', 'status': 'dimensioned',
                            'view': frame.id, 'role': role + ':drop'})
    for s in segments:                        # steep members (head tube, seat tube): their angle to the horizontal, at the lower end
        rise = math.degrees(math.atan2(abs(s['u'][1]), abs(s['u'][0])))
        if not 45.0 <= rise <= 89.5:
            continue
        low, high = (s['a'], s['b']) if s['a'][1] < s['b'][1] else (s['b'], s['a'])
        up = ((high[0] - low[0]) / s['length'], (high[1] - low[1]) / s['length'])
        level = (1.0 if up[0] >= 0 else -1.0, 0.0)
        reach = ARC_RADII[-1] + 8.0
        out.line(low, (low[0] + level[0] * reach, low[1]), narrow, 'centre', role + ':level', 'chain')
        _angle_mark(out, low, level, up, ARC_RADII[-1], rise, narrow, role + ':angle', arrowhead)
        records.append({'feature': f'{s["name"]} to horizontal', 'quantity': f'angle {rise:.1f} deg', 'status': 'dimensioned',
                        'view': frame.id, 'role': role + ':angle'})
    return records
