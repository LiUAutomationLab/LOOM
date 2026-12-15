"""Reading the wires of a harness from an electrical program (gap audit 2026-12-13, TR-126): a from-to table (CSV or Excel) or a KBL file (VDA 4964).

Both give the rows a Harness is written with, so what is read is shown in the same table as typed wires and nothing is put in the model before the person says so:

    {'wires': ['label|FROM|TO|type|colour|from pin|to pin|signal', ...], 'connectors': ['NODE|housing|pins|part number', ...],
     'segments': ['FROM>TO', ...], 'nodes': [{'name', 'at': [x, y, z] in mm or None}], 'notes': [what could not be read, in plain words]}

A from-to table says which wire goes where and nothing about the way: it has no segments. KBL has all of it."""
from __future__ import annotations

import csv
import io
import re
import tempfile
from pathlib import Path

LIMIT = 8_000_000
# the words a column is headed with, in the order they are tried; every heading is read in small letters with spaces for _, - and .
HEADINGS = {
    'from pin': ('from pin', 'from cavity', 'from terminal', 'pin 1', 'pin a', 'pin from', 'source pin', 'from contact', 'cavity 1', 'start pin'),
    'to pin': ('to pin', 'to cavity', 'to terminal', 'pin 2', 'pin b', 'pin to', 'target pin', 'destination pin', 'to contact', 'cavity 2', 'end pin'),
    'from': ('from', 'from connector', 'from component', 'from device', 'source', 'start', 'connector 1', 'connector a', 'component 1', 'from node'),
    'to': ('to', 'to connector', 'to component', 'to device', 'target', 'destination', 'end', 'connector 2', 'connector b', 'component 2', 'to node'),
    'wire': ('wire', 'wire number', 'wire no', 'wire name', 'wire id', 'label', 'name', 'number', 'id', 'conductor'),
    'type': ('type', 'cable', 'wire type', 'cable type', 'wire part number', 'spool', 'material', 'part number'),
    'size': ('cross section', 'crosssection', 'size', 'area', 'gauge', 'csa', 'mm2', 'section'),
    'colour': ('colour', 'color', 'wire colour', 'wire color', 'col'),
    'signal': ('signal', 'signal name', 'net', 'net name', 'function', 'circuit'),
}


def cable_types():
    from mtstudio.kernel.geometry_specs import _pack
    return _pack('cable_types.json')


def _clean(text):
    return re.sub(r'\s+', ' ', str(text or '')).replace('|', '/').replace('"', "'").strip()


def _wire_type(given, size, types, notes):
    """The cable type of the table for what the file says. A type that is not in the table is kept as the file has it, and told."""
    given = _clean(given)
    for name in types:
        if given and name.lower() == given.lower():
            return name
    number = re.search(r'\d+(?:[.,]\d+)?', str(size or ''))
    area = float(number.group(0).replace(',', '.')) if number and not re.search(r'awg', str(size), re.I) else None
    if area:
        match = next((name for name, row in types.items() if row.get('crossSection') and abs(row['crossSection'] - area) < 1e-6), None)
        if match:
            notes.add(f'{area:g} mm2 wires were given the type {match}')
            return match
    if given or size:
        notes.add(f"The cable table has no {given or _clean(size)}: choose a type for those wires")
        return given or _clean(size)
    notes.add('Some wires have no type: choose one')
    return ''


def _colour(text, notes):
    from mtstudio.kernel.geometry_harness import colour_of
    text = _clean(text)
    try:
        colour_of(text)
        return text
    except ValueError:
        notes.add(f'The colour {text!r} is not known and was left out')
        return ''


def read_rows(rows):
    """A from-to table as harness rows."""
    tidy = lambda cell: re.sub(r'[\s_\-.]+', ' ', str(cell or '')).strip().lower()
    head, columns = None, {}
    for index, row in enumerate(rows[:20]):      # a title block may stand above the headings
        words = [tidy(cell) for cell in row]
        found = {}
        for field, names in HEADINGS.items():
            at = next((words.index(name) for name in names if name in words and words.index(name) not in found.values()), None)
            if at is not None:
                found[field] = at
        if 'from' in found and 'to' in found:
            head, columns = index, found
            break
    if head is None:
        raise ValueError('No wire table found: the first sheet needs a row of headings with From and To')
    notes, wires, pins, nodes, types, names = set(), [], {}, [], cable_types(), set()
    skipped = 0
    for number, row in enumerate(rows[head + 1:], 1):
        cell = lambda field: _clean(row[columns[field]]) if field in columns and columns[field] < len(row) else ''
        if not any(_clean(value) for value in row):
            continue
        a, b = cell('from').replace('>', '-'), cell('to').replace('>', '-')
        if not a or not b:
            skipped += 1
            continue
        label = cell('wire') or f'W{number}'
        while label in names:
            label += "'"
            notes.add('Some wires had the same name: a mark was added')
        names.add(label)
        for node, pin in ((a, cell('from pin')), (b, cell('to pin'))):
            if node not in nodes:
                nodes.append(node)
            if pin:
                pins.setdefault(node, []).append(pin)
        wires.append('|'.join([label, a, b, _wire_type(cell('type'), cell('size'), types, notes), _colour(cell('colour'), notes), cell('from pin'), cell('to pin'), cell('signal')]).rstrip('|'))
    if not wires:
        raise ValueError('The wire table has headings but no wires')
    if skipped:
        notes.add(f'{skipped} rows have no From or no To and were left out')
    connectors = []
    for node in nodes:
        used = pins.get(node) or []
        if not used:
            continue
        if all(pin.isdigit() and 1 <= int(pin) <= 500 for pin in used):
            connectors.append(f'{node}|{node}|{max(int(pin) for pin in used)}|')
        else:
            notes.add(f'{node} has pins with names: give it a Connector part with those pin names')
    if connectors:
        notes.add('A table does not say how many pins a connector has: each was given its highest pin number')
    notes.add('A from-to table has no route: join the nodes with segments')
    return {'wires': wires, 'connectors': connectors, 'segments': [], 'nodes': [{'name': node, 'at': None} for node in nodes], 'notes': sorted(notes)}


# ---------------------------------------------------------------- KBL
def read_kbl(data):
    """A KBL file as harness rows: its nodes with their places, segments, connectors with their pins, and wires."""
    from xml.etree import ElementTree
    if b'<!DOCTYPE' in data or b'<!ENTITY' in data:
        raise ValueError('This file has a document type block, which a KBL file does not: it was not read')
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as error:
        raise ValueError(f'This is not a KBL file that can be read ({error})') from None
    local = lambda element: element.tag.rsplit('}', 1)[-1]
    if local(root) != 'KBL_container':
        raise ValueError('This is not a KBL file: it has no KBL_container')
    by_id = {e.get('id'): e for e in root.iter() if e.get('id')}
    kids = lambda element, name: [e for e in element if local(e) == name]
    text = lambda element, name: next((_clean(e.text) for e in element if local(e) == name), '') if element is not None else ''
    every = lambda name: [e for e in root.iter() if local(e) == name]
    refs = lambda element, name: [by_id[key] for e in kids(element, name) for key in (e.text or '').split() if key in by_id]
    notes, types = set(), cable_types()

    occurrences = every('Connector_occurrence')
    node_of, housings = {}, {}
    names, nodes = {}, []
    for element in kids(root, 'Node'):
        name = text(element, 'Id') or element.get('id')
        point = next(iter(refs(element, 'Cartesian_point')), None)
        at = [float(c.text) for c in kids(point, 'Coordinates')] if point is not None else None
        here = [e for e in refs(element, 'Referenced_components') if local(e) == 'Connector_occurrence']
        if here:
            name = text(here[0], 'Id') or name      # the connector's own name is the one wires are read by
            node_of[here[0].get('id')] = name
        name = name.replace('>', '-')
        names[element.get('id')] = name
        nodes.append({'name': name, 'at': (at + [0.0, 0.0, 0.0])[:3] if at else None})
    known = {row['name'] for row in nodes}
    pin_of, at_node = {}, {}      # contact point -> its pin and its node
    for occurrence in occurrences:
        node = node_of.get(occurrence.get('id')) or text(occurrence, 'Id')
        if node not in known:
            notes.add(f'Connector {node} is not at a node of the file')
        part = next(iter(refs(occurrence, 'Part')), None)
        cavities = [e for e in part.iter() if local(e) == 'Cavity'] if part is not None else []
        count = len(cavities) or next((int(n) for n in re.findall(r'\d+', text(part, 'Housing_type'))), 0)
        points = [e for e in kids(occurrence, 'Contact_points') if e.get('id')] + refs(occurrence, 'Contact_points')
        for point in points:
            pin = ''
            for cavity in refs(point, 'Contacted_cavity'):
                source = next(iter(refs(cavity, 'Part')), cavity)
                pin = text(source, 'Cavity_number') or pin
            pin = pin or text(point, 'Id').rsplit(':', 1)[-1]
            pin_of[point.get('id')], at_node[point.get('id')] = pin, node
            count = max(count, int(pin) if pin.isdigit() else 0)
        housings[node] = f"{node}|{text(part, 'Abbreviation') or text(part, 'Part_number') or node}|{max(1, min(500, count))}|{text(part, 'Part_number')}"
    segments, ends_of = [], {}
    for element in kids(root, 'Segment'):
        ends = [next(iter(refs(element, key)), None) for key in ('Start_node', 'End_node')]
        if None in ends or any(e.get('id') not in names for e in ends):
            notes.add('A segment has no start or no end and was left out')
            continue
        ends_of[element.get('id')] = [names[e.get('id')] for e in ends]
        segments.append('>'.join(ends_of[element.get('id')]))

    routed = {}
    for routing in kids(root, 'Routing'):
        wire = next(iter(refs(routing, 'Routed_wire')), None)
        if wire is not None:
            routed[wire.get('id')] = [e.get('id') for e in refs(routing, 'Segments')]
    parents = {child: parent for parent in root.iter() for child in parent}
    wires, labels = [], set()
    for connection in every('Connection'):
        occurrence = next(iter(refs(connection, 'Wire')), None)
        label = text(occurrence, 'Wire_number') or text(connection, 'Id') or connection.get('id')
        holder = occurrence
        part = next(iter(refs(occurrence, 'Part')), None) if occurrence is not None else None
        if holder is not None and local(holder) == 'Core_occurrence':
            holder = parents.get(holder)
            part = next(iter(refs(holder, 'Part')), part)
            notes.add('A cable with several cores was read as one wire for each core')
        area = next((text(e, 'Value_component') for e in (part if part is not None else ()) if local(e) == 'Cross_section_area'), '')
        cable = _wire_type(text(part, 'Part_number'), area, types, notes)
        colour = next((text(e, 'Colour_value') for e in (part if part is not None else ()) if local(e) == 'Cover_colour'), '')
        points = []
        for end in sorted(kids(connection, 'Extremities'), key=lambda e: float(text(e, 'Position_on_wire') or 0)):
            point = next(iter(refs(end, 'Contact_point')), None)
            if point is not None and point.get('id') in at_node:
                points.append((at_node[point.get('id')], pin_of[point.get('id')]))
        ends = _ends_of_route([ends_of[key] for key in routed.get(connection.get('id'), routed.get(occurrence.get('id') if occurrence is not None else None, [])) if key in ends_of])
        if len(points) < 2 and ends:
            have = {name for name, _ in points}
            points = points + [(name, '') for name in ends if name not in have]
        if len(points) < 2:
            notes.add(f'Wire {label} does not say where it ends and was left out')
            continue
        while label in labels:
            label += "'"
        labels.add(label)
        (a, pin_a), (b, pin_b) = points[0], points[1]
        wires.append('|'.join([label, a, b, cable, _colour(_kbl_colour(colour), notes), pin_a, pin_b, text(connection, 'Signal_name')]).rstrip('|'))
    if not segments and not wires:
        raise ValueError('The KBL file has no segments and no wires')
    if any(local(e) == 'Splice' or local(e) == 'Splice_occurrence' for e in root.iter()):
        notes.add('The file has splices: name their nodes in Splices')
    return {'wires': wires, 'connectors': list(housings.values()), 'segments': segments, 'nodes': nodes, 'notes': sorted(notes)}


def _kbl_colour(code):
    """KBL's small letter codes (bl, sw) as the codes a harness is written with; a code that is the same in both is only made large."""
    # German short names, which many KBL files use (DIN 47002), and the English ones this program writes
    return {'sw': 'BK', 'ws': 'WH', 'rt': 'RD', 'gr': 'GY', 'ge': 'YE', 'gn': 'GN', 'br': 'BN', 'bl': 'BU', 'rd': 'RD', 'vi': 'VT', 'or': 'OG', 'rs': 'PK', 'tk': 'TQ', 'bk': 'BK'}.get(code.lower(), code.upper())


def _ends_of_route(segments):
    """The two end nodes of a chain of segments, the first end first."""
    if not segments:
        return []
    count = {}
    for pair in segments:
        for node in pair:
            count[node] = count.get(node, 0) + 1
    once = [node for pair in segments for node in pair if count[node] == 1]
    return [once[0], once[-1]] if len(once) == 2 else []


def read_file(name, data):
    """The harness rows of a file chosen by the person: .csv, .txt, .tsv, .xlsx, .xls, .kbl or .xml."""
    if len(data) > LIMIT:
        raise ValueError('The file is over 8 MB')
    suffix = Path(str(name)).suffix.lower()
    if suffix in ('.kbl', '.xml'):
        return read_kbl(data)
    if suffix in ('.xlsx', '.xls'):
        from mtstudio.kernel.geometry_sheet_cells import sheet_rows
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f'wires{suffix}'
            path.write_bytes(data)
            return read_rows(sheet_rows(path))
    if suffix in ('.csv', '.txt', '.tsv'):
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('cp1252', 'replace')      # what Excel on Windows writes
        first = next((line for line in text.splitlines() if line.strip()), '')
        sign = max(';\t,', key=first.count)
        return read_rows(list(csv.reader(io.StringIO(text), delimiter=sign)))
    raise ValueError('Choose a wire table (.csv, .xlsx, .xls) or a KBL file (.kbl)')


def types_listing():
    return {'types': [{'name': name, 'diameter': row['outsideDiameter'], 'crossSection': row.get('crossSection'), 'bendRadius': row['outsideDiameter'] * row['minRadiusStatic']}
                      for name, row in cable_types().items()]}


def read_posted(payload):
    """POST /api/p6/harness/read: {name, data} with the file as base64 (a data: address is fine)."""
    import base64
    import binascii
    data = str(payload.get('data') or '')
    try:
        return read_file(payload.get('name') or '', base64.b64decode(data.split(',', 1)[1] if data.startswith('data:') else data, validate=True))
    except binascii.Error:
        raise ValueError('The file did not arrive whole: choose it again') from None
