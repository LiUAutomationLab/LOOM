"""The parts of a wiring harness (gap audit 2026-12-13, TR-122, TR-123, TR-128, TR-129): connectors with pins and clips as parts, coverings for each segment,
splices and twisted wires.

A connector or a clip is a part with a port. The port carries what the harness needs (a connector: its housing, part number, pin names and the place of every
pin; a clip: the bundle it takes), so it moves with the part as every port does, and the harness follows."""
from __future__ import annotations

import math

MM = 1000.0
NODE_KINDS = ('connector', 'cable')


def part_nodes(parts, names):
    """The nodes the parts give: [{'name', 'position', 'direction', 'connector', 'clip'}]. names: other names for the parts, in their order."""
    names = [str(name).strip() for name in names]
    if len(names) > len(parts):
        raise ValueError(f'partNames has {len(names)} names for {len(parts)} parts')
    rows = []
    for k, part in enumerate(parts):
        ports = [port for port in part.get('ports') or [] if port.get('kind') in NODE_KINDS]
        if not ports:
            raise ValueError(f"Part {k + 1} in parts has no place for a wire. Use Connector or Cable clip, or give it a port of kind connector or cable with Port on part")
        name = names[k] if k < len(names) else ''
        for port in ports:
            label = port['name'] if not name else name if len(ports) == 1 else f"{name}.{port['name']}"
            connector = None
            if port.get('pins'):
                connector = {'node': label, 'housing': port.get('standard') or label, 'pins': len(port['pins']), 'part': port.get('partNumber', ''), 'used': {},
                             'pinNames': list(port['pins']), 'pinPoints': [list(p) for p in port.get('points') or []], 'isPart': True}
            rows.append({'name': label, 'position': list(port['position']), 'direction': list(port['direction']), 'connector': connector, 'clip': port.get('clip')})
    seen = set()
    for row in rows:
        if row['name'] in seen:
            raise ValueError(f"Two parts of the harness are both called {row['name']!r}: give each its own name in partNames")
        seen.add(row['name'])
    return rows


def _millimetres(text, what):
    """Metres from '0.5 mm' or '0.5' (millimetres)."""
    try:
        value = float(str(text).lower().replace('mm', '').strip())
    except ValueError:
        raise ValueError(f'{what} is a size in millimetres, not {text!r}')
    if not value >= 0:
        raise ValueError(f'{what} cannot be less than 0')
    return value / MM


def coverings(rows, segments, whole):
    """{segment index: (covering, what it adds to the diameter)}. A row is SEGMENT|covering|wall, for example A>S|tape|0.2 mm; `none` takes the covering of the
    whole harness off one segment. With no wall a covering adds 1 mm to the diameter, as the covering of the whole harness does."""
    from mtstudio.kernel.geometry_harness import COVERING
    out = {s['index']: (whole, COVERING if whole else 0.0) for s in segments}
    by_name = {s['name']: s['index'] for s in segments}
    for text in rows:
        fields = [x.strip() for x in str(text).split('|')]
        if len(fields) < 2 or not fields[1]:
            raise ValueError(f'A covering is written SEGMENT|covering|wall, for example A>S|tape|0.2 mm, not {text!r}')
        name = fields[0] if fields[0] in by_name else '>'.join(reversed(fields[0].split('>')))
        if name not in by_name:
            raise ValueError(f"Covering {text!r} names a segment that does not exist: {fields[0]!r}. Segments: {', '.join(by_name)}")
        if fields[1].lower() == 'none':
            out[by_name[name]] = ('', 0.0)
        else:
            out[by_name[name]] = (fields[1], 2 * _millimetres(fields[2], 'The wall of a covering') if len(fields) > 2 and fields[2] else COVERING)
    return out


def splices(rows, nodes, wires, connectors):
    """[{'node', 'wires'}]: the nodes where the wires that end there are joined."""
    out = []
    for node in [str(row).strip() for row in rows]:
        if node not in nodes:
            raise ValueError(f'Splice at a node that does not exist: {node!r}')
        if node in connectors:
            raise ValueError(f'Node {node} has a connector: a splice is a node of its own')
        ends = [w['label'] for w in wires if node in (w['from'], w['to'])]
        if len(ends) < 2:
            raise ValueError(f'The splice at {node} joins {len(ends)} wires: at least two must end there')
        out.append({'node': node, 'wires': ends})
    return out


def twist_factors(rows, wires):
    """{wire: how many times longer it is than the bundle}. A row is WIRE+WIRE|lay, the length of one full turn: CAN_H+CAN_L|30 mm. Each wire winds round the
    middle of the bunch, so it is sqrt(lay2 + (pi d)2) / lay times as long, d the circle the middles of the touching wires lie on."""
    by_label = {w['label']: w for w in wires}
    out = {}
    for text in rows:
        names, _, lay = str(text).partition('|')
        names = [name.strip() for name in names.split('+') if name.strip()]
        if len(names) < 2 or not lay.strip():
            raise ValueError(f'A twist is written WIRE+WIRE|length of one turn, for example CAN_H+CAN_L|30 mm, not {text!r}')
        for name in names:
            if name not in by_label:
                raise ValueError(f'Twist {text!r} names a wire that does not exist: {name!r}')
            if name in out:
                raise ValueError(f'Wire {name!r} is in two twists')
        if len({tuple(sorted(by_label[name]['path'])) for name in names}) != 1:
            raise ValueError(f'Twist {text!r}: the wires do not run over the same segments')
        turn = _millimetres(lay, 'The length of one turn')
        od = max(by_label[name]['od'] for name in names)
        if turn <= 2 * od:
            raise ValueError(f'Twist {text!r}: one turn must be longer than two wire diameters')
        around = od / math.sin(math.pi / len(names))
        for name in names:
            out[name] = math.sqrt(turn ** 2 + (math.pi * around) ** 2) / turn
    return out


def _pin_point(connector, pin):
    points = (connector or {}).get('pinPoints') or []
    return points[connector['pinNames'].index(pin)] if pin and points else None


def tail(connectors, node, pin, nodes):
    """The length of a wire from its node to its pin: 0 where the connector is only a line of text."""
    spot = _pin_point(connectors.get(node), pin)
    return math.dist(nodes[node], spot) if spot else 0.0


def clip_warnings(placed, segments):
    out = []
    for row in placed:
        room = (row['clip'] or {}).get('diameter')
        widest = max((s['diameter'] for s in segments if row['name'] in (s['a'], s['b'])), default=0.0)
        if room and widest > room + 1e-9:
            out.append(f"clip {row['name']} takes a {room * MM:.1f} mm bundle and this one is {widest * MM:.1f} mm")
    return out


def wire_ends(m):
    """The ends of the wires from the bundle to the pins of the connector parts, a round body each."""
    from mtstudio.kernel.geometry_kernel import native_solid
    by_node = {c['node']: c for c in m['connectors']}
    out = []
    for w in m['wires']:
        for node, pin in ((w['from'], w['fromPin']), (w['to'], w['toPin'])):
            spot = _pin_point(by_node.get(node), pin)
            if spot is None or math.dist(m['nodes'][node], spot) < 1e-6:
                continue
            solid = native_solid({'op': 'cylinder', 'start': m['nodes'][node], 'end': spot, 'radius': w['od'] / 2})
            solid['color'] = w['color']
            if w['mass']:
                solid['density'] = w['mass'] / (math.pi / 4 * w['od'] ** 2)
            solid['properties'] = {'Description': f"Wire {w['label']} to {node} pin {pin}", 'Harness wire end': m['name']}
            out.append(solid)
    return out


# ---------------------------------------------------------------- the parts themselves
def make_block(s):
    """Build op block_on_face: a box from a corner, its height along `axis` and its length along `along`."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid
    return _single_solid(BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*s['corner']), gp_Dir(*s['axis']), gp_Dir(*s['along'])), *s['size']).Shape(), 'Block')


def _frame(at, what):
    """(origin, outward, across, up) of a place on a face."""
    from mtstudio.kernel.geometry_kernel import _point
    origin, out = list(_point(at, 'at')), at.get('direction') if isinstance(at, dict) else None
    if not out:
        raise ValueError(f'{what} needs to know which way it faces: click the face it sits on')
    size = math.sqrt(sum(c * c for c in out))
    out = [c / size for c in out]
    guide = [0.0, 0.0, 1.0] if abs(out[2]) < 0.9 else [1.0, 0.0, 0.0]
    across = [guide[1] * out[2] - guide[2] * out[1], guide[2] * out[0] - guide[0] * out[2], guide[0] * out[1] - guide[1] * out[0]]
    size = math.sqrt(sum(c * c for c in across))
    across = [c / size for c in across]
    return origin, out, across, [out[1] * across[2] - out[2] * across[1], out[2] * across[0] - out[0] * across[2], out[0] * across[1] - out[1] * across[0]]


def _turned(across, up, angle):
    c, s = math.cos(angle), math.sin(angle)
    return [c * a + s * u for a, u in zip(across, up)], [c * u - s * a for a, u in zip(across, up)]


def _with_port(solid, port):
    return {**solid, 'ports': [*[p for p in solid.get('ports') or [] if p['name'] != port['name']], port]}


def op_connector(raw):
    """A connector with its pins: a plain housing block on a face, or the pins on a part that is there already (a supplier's STEP model)."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material
    pins, rows = int(raw.get('pins') or 0), int(raw.get('rows') or 1)
    names = [str(name).strip() for name in raw.get('pinNames') or []]
    pins = pins or len(names)
    if not 1 <= pins <= 500:
        raise ValueError('Connector: pins is a count from 1 to 500')
    if names and len(names) != pins:
        raise ValueError(f'Connector: {len(names)} pin names for {pins} pins')
    if len(set(names)) != len(names) or not all(names):
        raise ValueError('Connector: every pin needs its own name')
    if not 1 <= rows <= pins:
        raise ValueError(f'Connector: rows is from 1 to the number of pins ({pins})')
    name = str(raw.get('name') or '').strip()
    if not name:
        raise ValueError('Connector: give it a name, for example ECU. The wires use it')
    pitch, depth = _num(raw['pitch'], 'pitch', positive=True), _num(raw['depth'], 'depth', positive=True)
    breakout = _num(raw.get('breakout', 0.0), 'breakout', nonnegative=True)
    origin, out, across, up = _frame(raw['at'], 'A connector')
    across, up = _turned(across, up, float(raw.get('angle') or 0.0))
    columns = math.ceil(pins / rows)
    body = raw.get('solid')
    face = origin
    if not body:      # the housing: the pin field with one pitch round it, standing on the face it is put on
        width, height = (columns + 1) * pitch, (rows + 1) * pitch
        corner = [origin[k] - across[k] * width / 2 - up[k] * height / 2 for k in range(3)]
        body = native_solid({'op': 'block_on_face', 'corner': corner, 'axis': out, 'along': across, 'size': [width, height, depth]})
        body = op_assign_material({'solid': body, 'material': str(raw.get('material') or 'Nylon')})
        face = [origin[k] + out[k] * depth for k in range(3)]
    points = []
    for k in range(pins):      # pin 1 at the left of the top row, then along the row, as seen from the wires
        row, column = divmod(k, columns)
        points.append([face[i] + across[i] * (column - (columns - 1) / 2) * pitch + up[i] * ((rows - 1) / 2 - row) * pitch for i in range(3)])
    housing = str(raw.get('housing') or '').strip() or f'{pins} pin connector'
    number = str(raw.get('partNumber') or '').strip()
    port = {'name': name, 'position': [face[k] + out[k] * breakout for k in range(3)], 'direction': out, 'size': 0.0, 'kind': 'connector', 'standard': housing, 'stub': 0.0,
            'pins': names or [str(k + 1) for k in range(pins)], 'points': points, 'partNumber': number}
    solid = _with_port(body, port)
    solid['properties'] = {**(solid.get('properties') or {}), 'Description': f'Connector {housing}, {pins} pins', **({'Part number': number} if number else {})}
    return solid


def op_cable_clip(raw):
    """A clip a bundle runs through: a block with the hole for the bundle, standing on a face."""
    from mtstudio.kernel.geometry_kernel import KERNEL, _num, native_solid, op_assign_material
    name = str(raw.get('name') or '').strip()
    if not name:
        raise ValueError('Cable clip: give it a name, for example CLIP1. The segments use it')
    room, wall, width = (_num(raw[key], key, positive=True) for key in ('diameter', 'wall', 'width'))
    origin, out, across, up = _frame(raw['at'], 'A cable clip')
    along, side = _turned(across, up, float(raw.get('angle') or 0.0))
    wide, high = room + 2 * wall, room + 2 * wall
    corner = [origin[k] - along[k] * width / 2 - side[k] * wide / 2 for k in range(3)]
    block = native_solid({'op': 'block_on_face', 'corner': corner, 'axis': out, 'along': along, 'size': [width, wide, high]})
    middle = [origin[k] + out[k] * high / 2 for k in range(3)]
    hole = native_solid({'op': 'cylinder', 'start': [middle[k] - along[k] * width for k in range(3)], 'end': [middle[k] + along[k] * width for k in range(3)], 'radius': room / 2})
    made = KERNEL['booleanDifference'][3]({'target': block, 'tool': hole})
    made = op_assign_material({'solid': made.get('solid', made), 'material': str(raw.get('material') or 'Nylon')})
    port = {'name': name, 'position': middle, 'direction': along, 'size': room, 'kind': 'cable', 'standard': '', 'stub': 0.0, 'clip': {'diameter': room}}
    made = _with_port(made, port)
    made['properties'] = {**(made.get('properties') or {}), 'Description': f'Cable clip {room * MM:g} mm'}
    return made
