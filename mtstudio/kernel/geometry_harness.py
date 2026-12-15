"""Wiring harnesses as nodes, segments and wires (the KBL model).

A harness is written out, not inferred: **nodes** (connectors, clips and branch points, each a point with a name), **segments** between them (`"A>B"`), and **wires**
routed over the segments (`"label|FROM|TO|cable type"`). From that: the path of every wire through the tree, the members of every segment, the bundle diameter of every
segment (the members packed into a circle), the length of every wire (the segments it crosses plus slack), and one solid per segment. The wire list, the harness bill and
the nailboard (the tree laid flat on a plane at true lengths) read the record each segment solid carries.

Bundle diameter: one wire is its own diameter, two are side by side, more are packed at a density of 0.7 (a loose bundle of round wires); a covering adds 1 mm.
Where two segments meet at a node the bundle must bend: the radius is the most demanding member's static radius, and the node is flagged when a segment is too short for
the tangent of the bend.

Since 2026-12-14 (gap audit 2026-12-13, TR-122 to TR-129): `parts` gives the connectors and clips as parts, and each of their ports is a node that follows the part
(geometry_harness_parts.py); `path` smooth runs every segment as a curve that leaves its nodes along one line (geometry_harness_paths.py); `coverings` gives a
covering for each segment; `splices` names the nodes where wires join; `twists` twists wires together, with the length that takes."""
from __future__ import annotations

import csv
import io
import math
from collections import deque
from xml.sax.saxutils import escape

PACKING = 0.7
COVERING = 0.001


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _norm(v):
    return math.sqrt(sum(c * c for c in v))


def _unit(v):
    n = _norm(v)
    if n < 1e-12:
        raise ValueError('Two nodes of a segment are at the same place')
    return [c / n for c in v]


def bundle_diameter(diameters, covering=False):
    ds = sorted(diameters, reverse=True)
    if not ds:
        return 0.003 + (COVERING if covering else 0.0)
    if len(ds) == 1:
        d = ds[0]
    elif len(ds) == 2:
        d = ds[0] + ds[1]
    else:
        d = math.sqrt(sum(x * x for x in ds) / PACKING)
    return d + (COVERING if covering else 0.0)


def model(raw):
    """The harness as data: nodes, segments, wires with their paths, the diameter of every segment, warnings."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    from mtstudio.kernel.geometry_pipes import cable_types, _pack
    from mtstudio.kernel import geometry_harness_parts as parts_, geometry_harness_paths as paths_
    names = [str(n).strip() for n in raw.get('nodeNames') or []]
    points = [list(_point(p, 'nodes')) for p in raw.get('nodes') or []]
    placed = parts_.part_nodes(raw.get('parts') or [], raw.get('partNames') or [])     # the ports of connectors and clips: nodes that follow their part
    if len(names) != len(points) or not names and not placed:
        raise ValueError(f'Give every node a name: {len(points)} points but {len(names)} names')
    names, points = names + [row['name'] for row in placed], points + [row['position'] for row in placed]
    if len(set(names)) != len(names):
        raise ValueError('Node names must be different from each other')
    nodes = dict(zip(names, points))
    segments = []
    for k, text in enumerate(raw.get('segments') or []):
        parts = [x.strip() for x in str(text).split('>')]
        if len(parts) != 2 or not all(parts):
            raise ValueError(f"A segment is written FROM>TO, for example ECU>CLIP1, not {text!r}")
        for n in parts:
            if n not in nodes:
                raise ValueError(f"Segment {text!r} names a node that does not exist: {n!r}. Nodes: {', '.join(names)}")
        if math.dist(nodes[parts[0]], nodes[parts[1]]) < 1e-9:
            raise ValueError(f'Segment {text!r} has no length: its two nodes are at the same place')
        segments.append({'index': k, 'a': parts[0], 'b': parts[1], 'name': f'{parts[0]}>{parts[1]}', 'length': math.dist(nodes[parts[0]], nodes[parts[1]])})
    if not segments:
        raise ValueError('A harness needs at least one segment, for example ECU>CLIP1')
    adjacency = {n: [] for n in names}
    for s in segments:
        adjacency[s['a']].append((s['b'], s['index']))
        adjacency[s['b']].append((s['a'], s['index']))
    connectors = {row['name']: row['connector'] for row in placed if row['connector']}
    for text in raw.get('connectors') or []:   # NODE|housing|pins|part number: a connector sits at a node and has pins 1..pins
        fields = [x.strip() for x in str(text).split('|')]
        if len(fields) < 3 or not fields[0]:
            raise ValueError(f"A connector is written NODE|housing|pins|part number, for example ECU|AMP 8-pin|8|1-967616-1, not {text!r}")
        node, housing, count = fields[:3]
        if node not in nodes:
            raise ValueError(f"Connector {text!r} sits at a node that does not exist: {node!r}")
        if node in connectors:
            raise ValueError(f'Node {node} has two connectors: a node has one')
        if not (count.isascii() and count.isdigit()) or not 1 <= int(count) <= 500:
            raise ValueError(f'Connector {node}: pins is a count from 1 to 500, not {count!r}')
        connectors[node] = {'node': node, 'housing': housing or node, 'pins': int(count), 'part': fields[3] if len(fields) > 3 else '', 'used': {},
                            'pinNames': [str(number) for number in range(1, int(count) + 1)]}
    pack = _pack('cable_types.json')
    slack = _num(raw.get('slack', 0.0), 'slack', nonnegative=True)
    wires = []
    for text in raw.get('wires') or []:
        fields = [x.strip() for x in str(text).split('|')]
        if len(fields) < 4:
            raise ValueError(f"A wire is written label|FROM|TO|cable type, for example CAN_H|ECU|SENS|signal 4x0.25, not {text!r}")
        label, a, b, cable = fields[:4]
        color = fields[4] if len(fields) > 4 else ''
        pins = [str(int(pin)) if pin.isascii() and pin.isdigit() else pin for pin in (fields[5:7] + ['', ''])[:2]]      # pin 07 is pin 7: one pin carries one wire
        signal = fields[7] if len(fields) > 7 else ''
        for n in (a, b):
            if n not in nodes:
                raise ValueError(f"Wire {label!r} runs to a node that does not exist: {n!r}")
        for n, pin in ((a, pins[0]), (b, pins[1])):
            if not pin:
                continue
            if n not in connectors:
                raise ValueError(f"Wire {label!r} names pin {pin} at {n}, but {n} has no connector: add one with connectors, for example {n}|housing|8")
            if pin not in connectors[n]['pinNames']:
                known = connectors[n]['pinNames']
                span = f'1 to {len(known)}' if known == [str(number) for number in range(1, len(known) + 1)] else ', '.join(known)
                raise ValueError(f"Wire {label!r}: connector {n} has pins {span}, there is no pin {pin!r}")
            if pin in connectors[n]['used']:
                raise ValueError(f"Pin {pin} of connector {n} carries two wires: {connectors[n]['used'][pin]} and {label}")
            connectors[n]['used'][pin] = label
        if cable not in pack:
            raise ValueError(f"Wire {label!r}: no cable type {cable!r}. Types: {', '.join(cable_types())}")
        path = _path(adjacency, a, b)
        if path is None:
            raise ValueError(f'Wire {label!r} cannot get from {a} to {b}: the segments do not connect them')
        wires.append({'label': label, 'from': a, 'to': b, 'cable': cable, 'color': colour_of(color, label) or pack[cable].get('color', '#333333'), 'colorName': color, 'od': pack[cable]['outsideDiameter'] / 1000,
                      'fromPin': pins[0], 'toPin': pins[1], 'signal': signal or label, 'path': path, 'ratio': pack[cable]['minRadiusStatic'], 'mass': pack[cable].get('massPerMetre', 0.0)})
    covering = str(raw.get('covering') or 'none').strip()
    covering = '' if covering.lower() in ('', 'none') else covering
    covers = parts_.coverings(raw.get('coverings') or [], segments, covering)
    least = _num(raw.get('minBendRadius', 0.0), 'minBendRadius', nonnegative=True)
    for s in segments:
        members = [w for w in wires if s['index'] in w['path']]
        s['wires'] = [w['label'] for w in members]
        s['covering'], added = covers[s['index']]
        s['diameter'] = bundle_diameter([w['od'] for w in members]) + added
        s['ratio'] = max([w['ratio'] * w['od'] for w in members] + [least if members else 0.0])   # the most demanding member's static radius, or the one typed
        s['noRule'] = sorted({w['cable'] for w in members if not w['ratio']}) if not least else []      # wires whose table gives no least bend radius
    shape = paths_.shape_of_run(raw.get('path'), placed)
    warnings = paths_.lay(shape, nodes, segments, adjacency, wires, placed, least)
    factors = parts_.twist_factors(raw.get('twists') or [], wires)
    for w in wires:
        tails = parts_.tail(connectors, w['from'], w['fromPin'], nodes) + parts_.tail(connectors, w['to'], w['toPin'], nodes)     # from the node to the pin
        w['length'] = sum(segments[i]['length'] for i in w['path']) * factors.get(w['label'], 1.0) + tails + slack
        w['tails'], w['twisted'] = tails, w['label'] in factors
    splices = parts_.splices(raw.get('splices') or [], nodes, wires, connectors)
    warnings += parts_.clip_warnings(placed, segments)
    angles = {}
    for entry in raw.get('boardAngles') or []:   # "A>S|-45": the nailboard draws that segment at 45 degrees clockwise from the board's +x
        name, _, degrees = str(entry).partition('|')
        name = name.strip()
        if name not in {s['name'] for s in segments}:
            raise ValueError(f"boardAngles: segment {name!r} does not exist")
        try:
            angles[name] = float(degrees)
        except ValueError:
            raise ValueError(f"boardAngles: write each as SEGMENT|degrees, for example A>S|-45 (got {entry!r})")
    return {'name': str(raw.get('name') or 'harness').strip() or 'harness', 'nodes': nodes, 'segments': segments, 'wires': wires, 'warnings': warnings, 'adjacency': adjacency, 'covering': covering, 'boardAngles': angles, 'splices': splices,
            'connectors': [{k: v for k, v in c.items() if k != 'used'} | {'wires': dict(sorted(c['used'].items(), key=lambda kv: c['pinNames'].index(kv[0])))} for c in connectors.values()]}


def _path(adjacency, a, b):
    seen, queue = {a: []}, deque([a])
    while queue:
        n = queue.popleft()
        if n == b:
            return seen[n]
        for other, index in adjacency[n]:
            if other not in seen:
                seen[other] = seen[n] + [index]
                queue.append(other)
    return None


def harness_segment(raw):
    """Segment `index` of the harness as a solid: a round bundle of the packed diameter between its two nodes, with the harness model as its record."""
    return _segment_solid(model(raw), int(raw.get('index') or 0))


def harness_bundles(raw):
    """Every segment of the harness as a solid, and the ends of the wires that run to a pin of a connector part."""
    from mtstudio.kernel.geometry_harness_parts import wire_ends
    m = model(raw)
    return {'bundles': [_segment_solid(m, k) for k in range(len(m['segments']))], 'wireEnds': wire_ends(m)}


def segment_mass(m, s):
    """The mass of the wires in a segment (kg): the segments of a harness and the wire ends at its connectors add up to its harness bill."""
    total = 0.0
    for w in m['wires']:
        if s['index'] in w['path']:
            total += w['mass'] * (w['length'] - w['tails']) * s['length'] / sum(m['segments'][i]['length'] for i in w['path'])
    return total


def _segment_solid(m, index):
    from mtstudio.kernel.geometry_kernel import native_solid
    if not 0 <= index < len(m['segments']):
        raise ValueError(f"This harness has {len(m['segments'])} segments: there is no segment {index}")
    s = m['segments'][index]
    start, end = m['nodes'][s['a']], m['nodes'][s['b']]
    run = s.get('run')
    if run:      # a curve: two bends that meet in the middle
        solid = native_solid({'op': 'bent_tube', 'points': run['points'], 'diameter': s['diameter'], 'wall': 0.0, 'radius': run['radii'][0], 'radii': run['radii']})
    else:
        solid = native_solid({'op': 'cylinder', 'start': start, 'end': end, 'radius': s['diameter'] / 2})
    solid['properties'] = {'Run': 'harness', 'Description': f"Harness {m['name']} segment {s['name']}", 'Wires': ', '.join(s['wires']) or '(none)', 'Diameter': f"{s['diameter'] * 1000:.1f} mm",
                           'Cut length': f"{s['length'] * 1000:.1f} mm"}
    from mtstudio.kernel.geometry_kernel import op_assign_material
    solid = op_assign_material({'solid': solid, 'material': 'Nylon' if s['covering'] else 'Rubber'})   # a sleeve or the wire's own sheath
    solid['color'] = '#4a4f57'
    mass = segment_mass(m, s)
    if mass and solid.get('volume'):
        solid['density'] = mass / solid['volume']      # the bundle weighs what its wires weigh (TR-121)
    degree = {n: len(items) for n, items in m['adjacency'].items()}
    direction = run['start'] if run else _unit(_sub(end, start))
    solid['run'] = {'kind': 'cable', 'line': m['name'], 'points': run['points'] if run else [start, end], 'start': start, 'end': end, 'startDirection': direction,
                    'endDirection': run['end'] if run else [-c for c in direction], 'turns': s.get('turns') or [], 'noRule': s['noRule'],
                    'outsideDiameter': s['diameter'], 'wall': 0.0, 'radii': run['radii'] if run else [], 'minBendRadius': s['ratio'] if run else 0.0, 'length': s['length'], 'bends': len(run['radii']) if run else 0, 'harness': m['name'],
                    'interiorEnds': [e for e, n in (('start', s['a']), ('end', s['b'])) if degree[n] > 1], 'warnings': m['warnings'] if index == 0 else [],
                    'model': {'name': m['name'], 'wires': [{k: w[k] for k in ('label', 'from', 'to', 'cable', 'color', 'colorName', 'length', 'od', 'mass', 'fromPin', 'toPin', 'signal', 'twisted')} | {'segments': [m['segments'][i]['name'] for i in w['path']]} for w in m['wires']],
                              'segments': [{k: x[k] for k in ('name', 'a', 'b', 'length', 'diameter', 'wires', 'covering')} for x in m['segments']], 'nodes': m['nodes'], 'covering': m['covering'], 'boardAngles': m['boardAngles'], 'connectors': m['connectors'],
                              'splices': m['splices'], 'warnings': m['warnings']}}
    return solid


def _models(meshes):
    found = {}
    for mesh in meshes:
        run = mesh.get('run')
        if isinstance(run, dict) and run.get('model'):
            found.setdefault(run['model']['name'], run['model'])
    if not found:
        raise ValueError('The model has no harness: add Cables > Harness')
    return found


def wire_list(meshes):
    """CSV: every wire of every harness: from, to, cable, colour, length with slack, and the segments it runs over."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['harness', 'wire', 'from', 'from_pin', 'to', 'to_pin', 'signal', 'cable', 'color', 'length_mm', 'segments'])
    for name, m in sorted(_models(meshes).items()):
        for w in m['wires']:
            writer.writerow([name, w['label'], w['from'], w['fromPin'], w['to'], w['toPin'], w['signal'], w['cable'], w['color'], f"{w['length'] * 1000:.1f}", ' ; '.join(w['segments'])])
    return out.getvalue().encode('utf-8')


# The colour codes of IEC 60757, which wires are written with; a two-colour wire (GNYE) is drawn in its first colour.
COLOUR_CODES = {'BK': '#111111', 'BN': '#7a4a21', 'RD': '#d0021b', 'OG': '#f07d00', 'YE': '#f5d000', 'GN': '#1e9b3c', 'BU': '#1f5fd0', 'VT': '#7a2fb0', 'GY': '#8a8f96', 'WH': '#f4f4f4',
                'PK': '#f29ac0', 'TQ': '#2bb5b0', 'GD': '#c9a227', 'SR': '#c0c4c8'}


def colour_of(text, label=''):
    """#rrggbb of a wire's colour: a colour code (RD, BU, GNYE) or a #rrggbb; '' for none."""
    text = str(text or '').strip()
    if not text or text.startswith('#'):
        return text
    code = text.upper().replace('/', '').replace('-', '')
    if len(code) in (2, 4) and all(code[k:k + 2] in COLOUR_CODES for k in range(0, len(code), 2)):
        return COLOUR_CODES[code[:2]]
    raise ValueError(f"Wire {label!r}: no colour {text!r}. Use a colour code ({', '.join(COLOUR_CODES)}) or #rrggbb")


KBL_COLOURS = {'bk': (0, 0, 0), 'bl': (0, 0, 255), 'br': (140, 90, 40), 'gn': (0, 160, 0), 'gy': (128, 128, 128), 'or': (255, 140, 0), 'rd': (230, 0, 0), 'vt': (140, 0, 200), 'wh': (255, 255, 255), 'ye': (255, 220, 0)}


def _colour_code(hex_colour):
    """The KBL colour abbreviation nearest to a #rrggbb colour."""
    try:
        r, g, b = (int(hex_colour.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return 'gy'
    return min(KBL_COLOURS, key=lambda k: sum((x - y) ** 2 for x, y in zip((r, g, b), KBL_COLOURS[k])))


def kbl(meshes):
    """The harness as a KBL (VDA 4964, version 2.4) file: the nodes with their points, the segments between them with length and cross-section, the wires as
    occurrences of a wire part and a connection each, and the routing of each wire over its segments. Lengths are in millimetres.

    The element names and their order follow a real KBL 2.4 sample file (the ProSTEP Component Box); there was no schema to validate against, so a harness tool
    may want its own check. A connector written at a node becomes a connector housing part, a connector occurrence and a contact point for each pin that carries a wire, and a wire written
    to pins gets an extremity at each end; the class pages of the ProSTEP wiki give the elements and relations, the cavities and terminals are left out, and the layout is unvalidated."""
    models = _models(meshes)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<kbl:KBL_container id="KBL_container" version_id="2.4" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:kbl="http://www.prostep.org/Car_electric_container/KBL2.3/KBLSchema">']

    def text(tag, value, indent=1):
        out.append(f'{chr(9) * indent}<{tag}>{escape(str(value))}</{tag}>')

    def amount(tag, unit, value, ident, indent):
        out.append(f'{chr(9) * indent}<{tag} id="{ident}">')
        text('Unit_component', unit, indent + 1)
        text('Value_component', f'{value:.6f}', indent + 1)
        out.append(f'{chr(9) * indent}</{tag}>')

    mm, mm2 = 'Unit_mm', 'Unit_mm2'
    safe = lambda s: ''.join(c if c.isalnum() else '_' for c in str(s))
    points = {}
    for h, m in sorted(models.items()):
        for node, p in m['nodes'].items():
            points[(h, node)] = f'Cartesian_point_{safe(h)}_{safe(node)}'
            out.append(f'	<Cartesian_point id="{points[(h, node)]}">')
            for c in p:
                text('Coordinates', f'{c * 1000:.6f}', 2)
            out.append('	</Cartesian_point>')
    cables = {}
    for h, m in sorted(models.items()):
        for w in m['wires']:
            cables.setdefault(w['cable'], w)
    for cable, w in sorted(cables.items()):
        out.append(f'	<General_wire id="General_wire_{safe(cable)}">')
        for tag, value in (('Part_number', cable), ('Company_name', 'LOOM'), ('Version', '1'), ('Abbreviation', cable), ('Description', f'Cable {cable}')):
            text(tag, value, 2)
        amount('Outside_diameter', mm, w['od'] * 1000, f'Outside_diameter_{safe(cable)}', 2)
        out.append(f'		<Cover_colour id="Cover_colour_{safe(cable)}">')
        text('Colour_type', 'Grundfarbe', 3)
        text('Colour_value', _colour_code(w['color']), 3)
        out.append('		</Cover_colour>')
        out.append('	</General_wire>')
    housings = {}
    for h, m in sorted(models.items()):
        for c in m['connectors']:
            housings.setdefault(c['part'] or c['housing'], c)
    for part, c in sorted(housings.items()):   # one housing part for each connector type
        out.append(f'	<Connector_housing id="Connector_housing_{safe(part)}">')
        for tag, value in (('Part_number', part), ('Company_name', 'LOOM'), ('Version', '1'), ('Abbreviation', c['housing']), ('Description', f"Connector {c['housing']}, {c['pins']} pins")):
            text(tag, value, 2)
        text('Housing_type', f"{c['pins']} pins", 2)
        out.append('	</Connector_housing>')
    contact_ids = {}
    for h, m in sorted(models.items()):
        for c in m['connectors']:
            for pin in c['wires']:   # a contact point for each pin that carries a wire
                contact_ids[(h, c['node'], pin)] = f'Contact_point_{safe(h)}_{safe(c["node"])}_{safe(pin)}'
                out.append(f'	<Contact_point id="{contact_ids[(h, c["node"], pin)]}">')
                text('Id', f"{c['node']}:{pin}", 2)
                out.append('	</Contact_point>')
    for h, m in sorted(models.items()):
        out.append(f'	<Harness id="Harness_{safe(h)}">')
        for tag, value in (('Part_number', h), ('Company_name', 'LOOM'), ('Version', '1'), ('Abbreviation', h), ('Description', f'Harness {h}'), ('Car_classification_level_2', '/NULL'),
                           ('Model_year', '/NULL'), ('Content', 'harness complete set')):
            text(tag, value, 2)
        for k, w in enumerate(m['wires']):
            out.append(f'		<Connection id="Connection_{safe(h)}_{k}">')
            text('Id', w['label'], 3)
            text('Signal_name', w['signal'], 3)
            text('Wire', f'Wire_occurrence_{safe(h)}_{k}', 3)
            for end, position in (('from', '0.0'), ('to', '1.0')):   # the contact point at each end, where the wire is written to a pin
                pin = w[end + 'Pin']
                if pin:
                    out.append(f'			<Extremities id="Extremity_{safe(h)}_{k}_{end}">')
                    text('Contact_point', contact_ids[(h, w[end], pin)], 4)
                    text('Position_on_wire', position, 4)
                    out.append('			</Extremities>')
            out.append('		</Connection>')
        for c in m['connectors']:
            out.append(f'		<Connector_occurrence id="Connector_occurrence_{safe(h)}_{safe(c["node"])}">')
            text('Id', c['node'], 3)
            text('Part', f'Connector_housing_{safe(c["part"] or c["housing"])}', 3)
            for pin in c['wires']:
                text('Contact_points', contact_ids[(h, c['node'], pin)], 3)
            out.append('		</Connector_occurrence>')
        for k, w in enumerate(m['wires']):
            out.append(f'		<General_wire_occurrence xsi:type="kbl:Wire_occurrence" id="Wire_occurrence_{safe(h)}_{k}">')
            text('Part', f'General_wire_{safe(w["cable"])}', 3)
            out.append(f'			<Length_information id="Length_information_{safe(h)}_{k}">')
            text('Length_type', 'DMU', 4)
            amount('Length_value', mm, w['length'] * 1000, f'Length_value_{safe(h)}_{k}', 4)
            out.append('			</Length_information>')
            text('Wire_number', w['label'], 3)
            out.append('		</General_wire_occurrence>')
        out.append('	</Harness>')
    for h, m in sorted(models.items()):
        for node in m['nodes']:
            out.append(f'	<Node id="Node_{safe(h)}_{safe(node)}">')
            text('Id', node, 2)
            text('Cartesian_point', points[(h, node)], 2)
            out.append('	</Node>')
    for h, m in sorted(models.items()):
        for k, w in enumerate(m['wires']):
            out.append(f'	<Routing id="Routing_{safe(h)}_{k}">')
            text('Routed_wire', f'Connection_{safe(h)}_{k}', 2)
            text('Segments', ' '.join(f'Segment_{safe(h)}_{safe(s)}' for s in w['segments']), 2)
            out.append('	</Routing>')
    for h, m in sorted(models.items()):
        for s in m['segments']:
            out.append(f'	<Segment id="Segment_{safe(h)}_{safe(s["name"])}">')
            text('Id', s['name'], 2)
            amount('Virtual_length', mm, s['length'] * 1000, f'Virtual_length_{safe(h)}_{safe(s["name"])}', 2)
            text('Form', 'circular', 2)
            text('End_node', f'Node_{safe(h)}_{safe(s["b"])}', 2)
            text('Start_node', f'Node_{safe(h)}_{safe(s["a"])}', 2)
            out.append(f'		<Cross_section_area_information id="Cross_section_area_{safe(h)}_{safe(s["name"])}">')
            text('Value_determination', 'reserved', 3)
            amount('Area', mm2, math.pi / 4 * (s['diameter'] * 1000) ** 2, f'Area_{safe(h)}_{safe(s["name"])}', 3)
            out.append('		</Cross_section_area_information>')
            out.append('	</Segment>')
    out.append(f'	<Unit id="{mm2}">')
    for tag, value in (('Si_unit_name', 'metre'), ('Si_prefix', 'milli'), ('Si_dimension', 'square')):
        text(tag, value, 2)
    out.append('	</Unit>')
    out.append(f'	<Unit id="{mm}">')
    for tag, value in (('Si_unit_name', 'metre'), ('Si_prefix', 'milli')):
        text(tag, value, 2)
    out.append('	</Unit>')
    out.append('</kbl:KBL_container>')
    return (chr(10).join(out) + chr(10)).encode('utf-8')


def vec(meshes):
    """The harness as a VEC (Vehicle Electric Container, VDA 4968, version 1.1.3) file, a subset: for each cable type a part master (the wire, its colour, outside diameter and minimum bend
    radius), and for each harness a harness description with its wires as components (length at each end), the topology (nodes, and segments with length and cross-section), the 3D
    geometry of the nodes and segments, and the routing of each wire over its segments. Lengths are in millimetres.

    The element names, the order of the root's children and the way elements refer to each other (by id text, several segment ids in one Segment element) follow the ProSTEP Old Beetle
    sample, which is the only description of the format that was available: there was no schema to validate against, and the sample's terminals, signals and connections have no counterpart in the harness model, so they are left out. A connector written
    at a node (`connectors`) is written from the class pages of the ProSTEP wiki (VEC 1.1.3: ConnectorHousingRole, ConnectorHousingSpecification, Slot, CavityReference, Cavity): a part master for
    the housing with one slot and a cavity for each pin, a component with a housing role that points at it, and a reference to each cavity. The pages show no document example and do not say how a
    wire end reaches a cavity (it goes through connection ends and component ports), so a wire's pins are in the wire list and the KBL file and not yet in the VEC file. A VEC tool may want its
    own check, and may ask for those."""
    import datetime
    from mtstudio.kernel.geometry_pipes import _pack
    models = _models(meshes)
    safe = lambda s: ''.join(c if c.isalnum() else '_' for c in str(s))
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<ns2:VecContent xmlns:ns2="http://www.prostep.org/ecad-if/2011/vec" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" id="id_vec_content_1">']

    def tag(name, value, indent=1):
        out.append(f'{chr(9) * indent}<{name}>{escape(str(value))}</{name}>')

    def open_(name, ident, indent=1, extra=''):
        out.append(f'{chr(9) * indent}<{name} id="{ident}"{extra}>')

    def close(name, indent=1):
        out.append(f'{chr(9) * indent}</{name}>')

    def number(name, unit, value, ident, indent):
        open_(name, ident, indent)
        tag('UnitComponent', unit, indent + 1)
        tag('ValueComponent', f'{value:.6f}', indent + 1)
        close(name, indent)

    def text(name, value, ident, indent, code='En'):
        open_(name, ident, indent, ' xsi:type="ns2:LocalizedString"')
        tag('LanguageCode', code, indent + 1)
        tag('Value', value, indent + 2 - 1)
        close(name, indent)

    mm, mm2 = 'id_unit_mm', 'id_unit_mm2'
    tag('VecVersion', '1.1.3')
    tag('GeneratingSystemName', 'LOOM')
    tag('DateOfCreation', datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000+00:00'))
    tag('GeneratingSystemVersion', '1')
    cables = {}
    for h, m in sorted(models.items()):
        for w in m['wires']:
            cables.setdefault(w['cable'], w)
    pack = _pack('cable_types.json')
    for cable, w in sorted(cables.items()):   # a part master for each cable type: the wire as a single element with its insulation
        c, doc = safe(cable), f'id_docu_ver_wire_{safe(cable)}'
        open_('DocumentVersion', doc, 1, ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
        tag('CompanyName', 'LOOM', 2)
        tag('DocumentNumber', cable, 2)
        tag('DocumentType', 'PartMaster', 2)
        tag('DocumentVersion', '1', 2)
        tag('CreatingSystem', 'LOOM', 2)
        tag('ReferencedPart', f'id_part_ver_wire_{c}', 2)
        open_('Specification', f'id_insulation_spec_{c}', 2, ' xsi:type="ns2:InsulationSpecification"')
        tag('Identification', f'Insulation {cable}', 3)
        open_('BaseColor', f'id_color_{c}', 3)
        tag('Key', _colour_code(w['color']), 4)
        tag('ReferenceSystem', 'VobesSpecific', 4)
        close('BaseColor', 3)
        close('Specification', 2)
        open_('Specification', f'id_wire_element_spec_{c}', 2, ' xsi:type="ns2:WireElementSpecification"')
        tag('Identification', f'Element {cable}', 3)
        number('MinBendRadiusStatic', mm, pack[cable]['outsideDiameter'] * float(pack[cable]['minRadiusStatic']), f'id_min_bend_{c}', 3)
        number('OutsideDiameter', mm, w['od'] * 1000, f'id_od_{c}', 3)
        tag('InsulationSpecification', f'id_insulation_spec_{c}', 3)
        close('Specification', 2)
        open_('Specification', f'id_wire_{c}', 2, ' xsi:type="ns2:WireSpecification"')
        tag('Identification', cable, 3)
        tag('SpecialPartType', 'SingleCoreWire', 3)
        tag('DescribedPart', f'id_part_ver_wire_{c}', 3)
        tag('WireElementSpecification', f'id_wire_element_spec_{c}', 3)
        open_('WireElement', f'id_wire_element_{c}', 3)
        tag('Identification', f'Element {cable}', 4)
        tag('WireElementSpecification', f'id_wire_element_spec_{c}', 4)
        close('WireElement', 3)
        close('Specification', 2)
        close('DocumentVersion')
    housings = {}
    for h, m in sorted(models.items()):
        for c in m['connectors']:
            housings.setdefault(c['part'] or c['housing'], c)
    for part, c in sorted(housings.items()):   # a part master for each connector housing: one slot with a cavity for each pin
        p = safe(part)
        open_('DocumentVersion', f'id_docu_ver_housing_{p}', 1, ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
        tag('CompanyName', 'LOOM', 2)
        tag('DocumentNumber', part, 2)
        tag('DocumentType', 'PartMaster', 2)
        tag('DocumentVersion', '1', 2)
        tag('CreatingSystem', 'LOOM', 2)
        tag('ReferencedPart', f'id_part_ver_housing_{p}', 2)
        open_('Specification', f'id_housing_spec_{p}', 2, ' xsi:type="ns2:ConnectorHousingSpecification"')
        tag('Identification', c['housing'], 3)
        open_('Slot', f'id_slot_{p}', 3)
        tag('SlotNumber', '1', 4)
        for pin, shown in enumerate(c.get('pinNames') or range(1, c['pins'] + 1), 1):
            open_('Cavity', f'id_cavity_{p}_{pin}', 4)
            tag('CavityNumber', str(shown), 5)
            close('Cavity', 4)
        close('Slot', 3)
        close('Specification', 2)
        close('DocumentVersion')
    for h, m in sorted(models.items()):
        k = safe(h)
        open_('DocumentVersion', f'id_docu_ver_harness_{k}', 1, ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
        text('Description', f'Harness {h}', f'id_desc_{k}', 2)
        tag('CompanyName', 'LOOM', 2)
        tag('DocumentNumber', h, 2)
        tag('DocumentType', 'HarnessDescription', 2)
        tag('DocumentVersion', '1', 2)
        tag('CreatingSystem', 'LOOM', 2)
        open_('Specification', f'id_composition_spec_{k}', 2, ' xsi:type="ns2:CompositionSpecification"')
        tag('Identification', 'Components', 3)
        for n, w in enumerate(m['wires']):
            open_('Component', f'id_part_occurrence_{k}_{n}', 3)
            tag('Identification', w['label'], 4)
            open_('Role', f'id_wire_role_{k}_{n}', 4, ' xsi:type="ns2:WireRole"')
            tag('Identification', w['label'], 5)
            tag('WireSpecification', f'id_wire_{safe(w["cable"])}', 5)
            open_('WireElementReference', f'id_wire_element_ref_{k}_{n}', 5)
            tag('Identification', w['label'], 6)
            tag('ReferencedWireElement', f'id_wire_element_{safe(w["cable"])}', 6)
            for end, position in (('from', '0.0'), ('to', '1.0')):
                open_('WireEnd', f'id_wire_end_{k}_{n}_{end}', 6)
                tag('Identification', f'{w["label"]} {w[end]}', 7)
                tag('PositionOnWire', position, 7)
                close('WireEnd', 6)
            open_('WireLength', f'id_wire_length_{k}_{n}', 6)
            tag('LengthType', 'DMU', 7)
            number('LengthValue', mm, w['length'] * 1000, f'id_wire_length_value_{k}_{n}', 7)
            close('WireLength', 6)
            close('WireElementReference', 5)
            close('Role', 4)
            tag('Part', f'id_part_ver_wire_{safe(w["cable"])}', 4)
            close('Component', 3)
        for c in m['connectors']:   # a connector sits at a node: one housing role with its slot and a reference to each cavity
            p, node = safe(c['part'] or c['housing']), safe(c['node'])
            open_('Component', f'id_connector_occurrence_{k}_{node}', 3)
            tag('Identification', c['node'], 4)
            open_('Role', f'id_housing_role_{k}_{node}', 4, ' xsi:type="ns2:ConnectorHousingRole"')
            tag('Identification', c['node'], 5)
            tag('ConnectorHousingSpecification', f'id_housing_spec_{p}', 5)
            open_('SlotReference', f'id_slot_ref_{k}_{node}', 5)
            tag('Identification', '1', 6)
            for pin in range(1, c['pins'] + 1):
                open_('CavityReference', f'id_cavity_ref_{k}_{node}_{pin}', 6)
                tag('Identification', str(pin), 7)
                tag('ReferencedCavity', f'id_cavity_{p}_{pin}', 7)
                close('CavityReference', 6)
            close('SlotReference', 5)
            close('Role', 4)
            tag('Part', f'id_part_ver_housing_{p}', 4)
            close('Component', 3)
        close('Specification', 2)
        degree = {name: 0 for name in m['nodes']}
        for s in m['segments']:
            degree[s['a']] += 1
            degree[s['b']] += 1
        open_('Specification', f'id_topology_spec_{k}', 2, ' xsi:type="ns2:TopologySpecification"')
        tag('Identification', 'Topology', 3)
        for node in m['nodes']:
            open_('TopologyNode', f'id_topo_node_{k}_{safe(node)}', 3)
            tag('Identification', node, 4)
            tag('NodeType', 'JUNCTION' if degree[node] > 2 else 'END_NODE', 4)
            close('TopologyNode', 3)
        for s in m['segments']:
            sid = f'{k}_{safe(s["name"])}'
            open_('TopologySegment', f'id_topo_segment_{sid}', 3)
            tag('Identification', s['name'], 4)
            tag('Form', 'CIRCULAR', 4)
            tag('EndNode', f'id_topo_node_{k}_{safe(s["b"])}', 4)
            tag('StartNode', f'id_topo_node_{k}_{safe(s["a"])}', 4)
            open_('CrossSectionAreaInformation', f'id_topo_seg_csa_{sid}', 4)
            number('Area', mm2, math.pi / 4 * (s['diameter'] * 1000) ** 2, f'id_topo_seg_area_{sid}', 5)
            tag('ValueDetermination', 'Estimated', 5)
            tag('CrossSectionAreaType', 'reserved', 5)
            close('CrossSectionAreaInformation', 4)
            open_('LengthInformation', f'id_topo_seg_length_{sid}', 4)
            number('Length', mm, s['length'] * 1000, f'id_topo_seg_length_value_{sid}', 5)
            tag('Classification', 'Designed', 5)
            close('LengthInformation', 4)
            close('TopologySegment', 3)
        close('Specification', 2)
        open_('Specification', f'id_building_block_3d_{k}', 2, ' xsi:type="ns2:BuildingBlockSpecification3D"')
        tag('Identification', 'Geometry', 3)
        tag('BaseUnit', mm, 3)
        for node, p in m['nodes'].items():
            open_('CartesianPoint', f'id_cart_point_{k}_{safe(node)}', 3)
            for axis, c in zip('XYZ', p):
                tag(axis, f'{c * 1000:.6f}', 4)
            close('CartesianPoint', 3)
        for node in m['nodes']:
            open_('GeometryNode', f'id_geo_node_{k}_{safe(node)}', 3)
            tag('Identification', node, 4)
            tag('ReferenceNode', f'id_topo_node_{k}_{safe(node)}', 4)
            tag('CartesianPoint', f'id_cart_point_{k}_{safe(node)}', 4)
            close('GeometryNode', 3)
        for s in m['segments']:
            sid = f'{k}_{safe(s["name"])}'
            direction = _unit(_sub(m['nodes'][s['b']], m['nodes'][s['a']]))
            open_('GeometrySegment', f'id_geo_segment_{sid}', 3)
            tag('Identification', s['name'], 4)
            tag('ReferenceSegment', f'id_topo_segment_{sid}', 4)
            for vector, sign in (('StartVector', 1), ('EndVector', 1)):
                open_(vector, f'id_cart_vec_{sid}_{vector}', 4)
                for axis, c in zip('XYZ', direction):
                    tag(axis, f'{sign * c:.6f}', 5)
                close(vector, 4)
            tag('EndNode', f'id_geo_node_{k}_{safe(s["b"])}', 4)
            tag('StartNode', f'id_geo_node_{k}_{safe(s["a"])}', 4)
            close('GeometrySegment', 3)
        close('Specification', 2)
        open_('Specification', f'id_routing_spec_{k}', 2, ' xsi:type="ns2:RoutingSpecification"')
        tag('Identification', 'Routing', 3)
        for n, w in enumerate(m['wires']):
            open_('Routing', f'id_routing_{k}_{n}', 3)
            tag('Identification', w['label'], 4)
            tag('RoutedElement', f'id_wire_element_ref_{k}_{n}', 4)
            open_('Path', f'id_path_{k}_{n}', 4)
            tag('Segment', ' '.join(f'id_topo_segment_{k}_{safe(s)}' for s in w['segments']), 5)
            close('Path', 4)
            close('Routing', 3)
        close('Specification', 2)
        close('DocumentVersion')
    for cable in sorted(cables):
        open_('PartVersion', f'id_part_ver_wire_{safe(cable)}', 1)
        tag('CompanyName', 'LOOM', 2)
        tag('PartNumber', cable, 2)
        tag('PartVersion', '1', 2)
        tag('PrimaryPartType', 'Wire', 2)
        close('PartVersion')
    for part in sorted(housings):
        open_('PartVersion', f'id_part_ver_housing_{safe(part)}', 1)
        tag('CompanyName', 'LOOM', 2)
        tag('PartNumber', part, 2)
        tag('PartVersion', '1', 2)
        tag('PrimaryPartType', 'ConnectorHousing', 2)
        close('PartVersion')
    for unit, name, exponent in ((mm, None, None), (mm2, None, 2)):
        out.append(f'	<Unit xsi:type="ns2:SIUnit" id="{unit}">')
        if exponent:
            tag('Exponent', exponent, 2)
        tag('SiUnitName', 'Metre', 2)
        tag('SiPrefix', 'Milli', 2)
        out.append('	</Unit>')
    out.append('</ns2:VecContent>')
    return (chr(10).join(out) + chr(10)).encode('utf-8')


def harness_bill(meshes):
    """CSV: the cable by type (wires, total length, mass), the bundle segments by diameter, and the coverings."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['harness', 'item', 'detail', 'quantity', 'length_m', 'mass_kg'])
    for name, m in sorted(_models(meshes).items()):
        by_cable = {}
        for w in m['wires']:
            row = by_cable.setdefault(w['cable'], [0, 0.0, 0.0])
            row[0] += 1
            row[1] += w['length']
            row[2] += w['length'] * w['mass']
        for cable, (count, length, mass) in sorted(by_cable.items()):
            writer.writerow([name, 'cable', cable, count, f'{length:.3f}', f'{mass:.4f}'])
        for c in m['connectors']:
            writer.writerow([name, 'connector', f"{c['housing']}{' ' + c['part'] if c['part'] else ''} at {c['node']}, {len(c['wires'])} of {c['pins']} pins used", 1, '', ''])
        total = sum(s['length'] for s in m['segments'])
        writer.writerow([name, 'bundle segments', f"{len(m['segments'])} segments, largest {max(s['diameter'] for s in m['segments']) * 1000:.1f} mm", len(m['segments']), f'{total:.3f}', ''])
        covers = {}
        for s in m['segments']:
            if s.get('covering'):
                covers.setdefault(s['covering'], []).append(s['length'])
        for cover, lengths in sorted(covers.items()):
            writer.writerow([name, 'covering', f'{cover} over every segment' if len(lengths) == len(m['segments']) else cover, len(lengths), f'{sum(lengths):.3f}', ''])
        for splice in m.get('splices') or []:
            writer.writerow([name, 'splice', f"at {splice['node']}, joins {', '.join(splice['wires'])}", 1, '', ''])
    return out.getvalue().encode('utf-8')


def board_layout(m):
    """The harness laid flat: ({node: (x, y)}, [(from, to, segment)]) in metres, y down the board. Each segment has its true length; the branches of a node
    fan out around the way their parent runs, or lie at the angle asked for in boardAngles."""
    names = list(m['nodes'])
    adjacency = {n: [] for n in names}
    for s in m['segments']:
        adjacency[s['a']].append((s['b'], s))
        adjacency[s['b']].append((s['a'], s))
    position, heading, done, queue = {names[0]: (0.0, 0.0)}, {names[0]: 0.0}, {names[0]}, [names[0]]
    lines = []
    while queue:
        n = queue.pop(0)
        children = [(o, s) for o, s in adjacency[n] if o not in done]
        count = len(children)
        for k, (o, s) in enumerate(children):
            if o in done:
                continue
            spread = 0.0 if count == 1 else math.radians(-55 + 110 * k / (count - 1))
            angle = heading[n] + spread
            if s['name'] in m.get('boardAngles', {}):   # drawn where the maker asked: degrees from the board's +x, clockwise on screen
                angle = math.radians(m['boardAngles'][s['name']])
            x, y = position[n]
            position[o] = (x + s['length'] * math.cos(angle), y + s['length'] * math.sin(angle))
            heading[o] = angle
            done.add(o)
            queue.append(o)
            lines.append((position[n], position[o], s))
    return position, lines


def nailboard_svg(meshes):
    """The harness laid flat on a plane at true segment lengths: the tree from its first node, each node's branches fanned out around the way their parent runs,
    bundle width by diameter, segment lengths marked, with the wire list beside it. A starting layout: the same data a manufacturer builds a board from."""
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="700" viewBox="0 0 1000 700" font-family="Arial, sans-serif" font-size="11"><rect width="100%" height="100%" fill="#fff"/>']
    y_text = 20
    for name, m in sorted(_models(meshes).items()):
        position, lines = board_layout(m)
        xs = [p[0] for p in position.values()] + [0.0]
        ys = [p[1] for p in position.values()] + [0.0]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
        scale = 560 / span
        place = lambda p: (40 + (p[0] - min(xs)) * scale, 330 + (p[1] - (min(ys) + max(ys)) / 2) * scale)
        out.append(f'<g class="nailboard" data-harness="{escape(name)}"><text x="40" y="{y_text}" font-weight="bold" font-size="13">NAILBOARD {escape(name.upper())}</text>')
        for a, b, s in lines:
            (x0, y0), (x1, y1) = place(a), place(b)
            out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#333" stroke-width="{max(2.0, s["diameter"] * 1000 * 0.9):.1f}" stroke-linecap="round"/>')
            out.append(f'<text x="{(x0 + x1) / 2 + 4:.1f}" y="{(y0 + y1) / 2 - 4:.1f}" fill="#0b5cad">{s["length"] * 1000:.0f} mm</text>')
        for n, p in position.items():
            x, y = place(p)
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#fff" stroke="#111"/><text x="{x + 8:.1f}" y="{y + 14:.1f}" font-weight="bold">{escape(n)}</text>')
        row = 60
        out.append('<text x="660" y="40" font-weight="bold">WIRES</text>')
        for w in m['wires']:
            out.append(f'<rect x="660" y="{row - 9}" width="10" height="10" fill="{escape(w["color"])}" stroke="#111"/><text x="676" y="{row}">{escape(w["label"])}  {escape(w["from"])} to {escape(w["to"])}  {w["length"] * 1000:.0f} mm  {escape(w["cable"])}</text>')
            row += 16
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out).encode('utf-8')
