"""What a pipe line is written to: the PCF file with every fitting, the spools and the comparison with a line list (audit TR-113, TR-114, TR-115, 2026-12-14).

`components` reads the pieces of a model once: what each is, where it meets its neighbours and how (BW butt weld, PL plain pipe end, FL flange, SC screwed or
socket, SO slip-on). The PCF, the spool list and the isometric (geometry_pipe_iso) are made from that one list, so they agree."""
from __future__ import annotations

import csv
import io
import math
import re

MEET = 1.5e-4      # metres: two ends that are joined
WELDED = ('BW', 'PL')
MADE = ('BW', 'PL', 'SO', 'SC')      # joints that stay together in the workshop: a spool ends only at a flange
KINDS = {'straight': 'PIPE', 'bend': 'ELBOW', 'tee': 'TEE', 'olet': 'OLET', 'flange': 'FLANGE', 'blind': 'FLANGE-BLIND', 'gasket': 'GASKET', 'bolt': 'BOLT', 'valve': 'VALVE', 'instrument': 'INSTRUMENT',
         'inline': 'MISC-COMPONENT', 'reducer': 'REDUCER-CONCENTRIC', 'cap': 'CAP', 'coupling': 'COUPLING', 'support': 'SUPPORT'}
SKEYS = {'bend': 'ELBW', 'tee': 'TEBW', 'olet': 'WTBW', 'reducer': 'RCBW', 'cap': 'KABW'}


def _code(text):
    return re.sub(r'[^A-Za-z0-9.,/+-]+', '-', str(text)).strip('-').upper()


def components(meshes):
    """[{index, kind, line, ends: [(place, bore, joint)], centre, branch, angle, skey, code, description, tag, bolt, mass, length, size}] of every piece of piping."""
    from mtstudio.kernel.geometry_pipefit import _crossing, line_tags
    from mtstudio.kernel.geometry_pipes import nominal_bore
    from mtstudio.kernel.geometry_tube import layout
    tags, out = line_tags(meshes), []
    fitted = any(isinstance(mesh.get('pipe_part'), dict) and mesh['pipe_part']['kind'] == 'straight' for mesh in meshes)

    def pipe_of(mesh, od, wall):
        material = str(mesh.get('material') or '')
        return {'code': _code(f'PIPE {od * 1000:g}x{wall * 1000:g} {material}'), 'description': f'Pipe {od * 1000:g} x {wall * 1000:g} mm' + (f', {material}' if material else '')}
    for index, mesh in enumerate(meshes):
        run, part, props = mesh.get('run'), mesh.get('pipe_part'), mesh.get('properties') or {}
        mass = (mesh.get('volume') or 0) * (mesh.get('density') or 0)
        common = {'index': index, 'line': tags.get(index) or '', 'mass': mass, 'tag': '', 'centre': None, 'branch': None, 'bolt': None, 'length': 0.0}
        if isinstance(part, dict) and part['kind'] in KINDS:
            kind, od = part['kind'], part['outsideDiameter']
            bore = nominal_bore(od, part.get('size'))
            if kind == 'bolt' and not part.get('bolt'):      # one record for the whole set
                out.append({**common, 'kind': 'bolting', 'ends': [], 'bore': bore, 'at': part['position'], 'code': _code(props.get('Part number', '')), 'description': part.get('description', '')})
                continue
            joints = part.get('ends') or {'straight': ('PL', 'PL'), 'reducer': ('BW', 'BW'), 'cap': ('BW',)}.get(kind, ('BW', 'BW'))
            bores = (bore, nominal_bore(part['smallDiameter'], part.get('smallSize'))) if part.get('smallDiameter') else (bore, bore)
            places = [part[key] for key in ('start', 'end') if part.get(key)]
            row = {**common, 'kind': kind, 'bore': bore, 'ends': [(place, b, joint) for place, b, joint in zip(places, bores, joints) if joint], 'at': part.get('position'), 'skey': part.get('skey') or SKEYS.get(kind, ''),
                   'tag': part.get('tag', ''), 'bolt': part.get('bolt'), 'code': _code(props.get('Part number') or kind), 'description': part.get('description') or props.get('Description') or kind}
            if kind == 'straight':
                row.update(pipe_of(mesh, od, part['wall']), length=math.dist(part['start'], part['end']))
            elif kind in ('tee', 'olet', 'bend'):
                row['centre'] = part['position']
                row['angle'] = part.get('angle')
                if kind != 'bend':
                    row['branch'] = (part['branch'], nominal_bore(part['branchDiameter'], part.get('branchSize')), 'BW')
                    if kind == 'olet':
                        row['ends'] = []
            elif kind in ('bolt', 'support'):
                row['ends'] = []
            out.append(row)
        elif isinstance(run, dict) and run.get('kind') in ('pipe', 'tube', 'hose') and not (run.get('partial') and fitted):
            od, bore = run['outsideDiameter'], nominal_bore(run['outsideDiameter'], run.get('size'))
            pieces, bends, _ = layout(run['points'], run['radii'] or run['minBendRadius'] or od)
            angles, first = iter(bends), True
            pieces = [piece for piece in pieces if piece[0] != 'line' or math.dist(piece[1], piece[2]) > 1e-7]
            for k, piece in enumerate(pieces):      # a pipe bent in one piece: its own pieces are not joined by welds
                last = k == len(pieces) - 1
                row = {**common, 'bore': bore, 'mass': mass if first else 0.0, 'skey': '', 'at': None, 'bent': True, **pipe_of(mesh, od, run['wall'])}
                ends = [(piece[1], bore, 'PL' if first else ''), (piece[-1], bore, 'PL' if last else '')]
                if piece[0] == 'line':
                    out.append({**row, 'kind': 'straight', 'ends': ends, 'length': math.dist(piece[1], piece[2])})
                else:
                    bend = next(angles)
                    out.append({**row, 'kind': 'bend', 'ends': ends, 'centre': _crossing(piece, bend['angle'], bend['radius']), 'angle': bend['angle'], 'skey': 'ELBW', 'length': bend['angle'] * bend['radius']})
                first = False
    if not any(row['kind'] in ('straight', 'bend') for row in out):
        raise ValueError('The model has no pipe runs to write: add Pipes > Pipe run or Fittings')
    return out


def joints(rows):
    """[(place, bore, first row, second row)]: where two ends are joined in the workshop, by a weld or a screwed joint."""
    ends = [(place, bore, joint, k) for k, row in enumerate(rows) for place, bore, joint in [*row['ends'], *([row['branch']] if row['branch'] else [])] if joint in MADE]
    out, cells = [], {}
    cell = lambda place: tuple(math.floor(c / 0.01) for c in place)      # ends by the 10 mm cube they lie in: a big plant has thousands
    for i, end in enumerate(ends):
        cells.setdefault(cell(end[0]), []).append((i, end))
    for i, (place, bore, joint, k) in enumerate(ends):
        x, y, z = cell(place)
        near = sorted((row for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for row in cells.get((x + dx, y + dy, z + dz), ()) if row[0] > i), key=lambda row: row[0])
        for _, (other, _, its, n) in near:
            if n != k and math.dist(place, other) < MEET and (not rows[k].get('bent') or not rows[n].get('bent') or rows[k]['index'] != rows[n]['index']):
                out.append((place, bore, k, n, joint in WELDED and its in WELDED))
                break
    return out


def spools(rows):
    """Every row gets `spool`: its number, line tag and a number from 1, for pieces that stay joined in the workshop; '' for what is fitted on site (flanged
    valves, gaskets, bolts, supports). A branch off a line is part of the spool it is welded to. Returns [(number, the rows)]."""
    group = list(range(len(rows)))

    def top(k):
        while group[k] != k:
            k = group[k]
        return k
    for _, _, a, b, _ in joints(rows):
        group[max(top(a), top(b))] = min(top(a), top(b))
    by_mesh = {}
    for k, row in enumerate(rows):      # the pieces of a pipe bent in one piece, and an olet on the pipe it stands on
        if row.get('bent'):
            other = by_mesh.setdefault(row['index'], k)
            group[max(top(k), top(other))] = min(top(k), top(other))
    from mtstudio.kernel.geometry_routecheck import _on_leg as on_leg
    for k, row in enumerate(rows):
        if row['kind'] in ('olet', 'coupling'):
            at = row['centre'] or row['at']
            for n, other in enumerate(rows):
                if other['kind'] == 'straight' and on_leg(other['ends'][0][0], other['ends'][1][0], at):
                    group[max(top(k), top(n))] = min(top(k), top(n))
    made, counts, names = {}, {}, {}
    for k, row in enumerate(rows):
        row['spool'] = ''
        if row['kind'] not in ('gasket', 'bolt', 'bolting', 'support'):
            made.setdefault(top(k), []).append(row)
    out = []
    for members in made.values():
        if not any(row['kind'] in ('straight', 'bend', 'tee') for row in members):
            continue      # a flanged valve, or a flange that meets no pipe
        line = next((row['line'] for row in members if row['line']), '') or 'SPOOL'
        counts[line] = counts.get(line, 0) + 1
        number = f'{line}-S{counts[line]}'
        for row in members:
            row['spool'] = number
        out.append((number, members))
    return out


# ---------------------------------------------------------------- PCF
def pcf(meshes):
    """An ISOGEN piping component file (millimetres): every piece of every line with its item code, the welds, the bolts of each joint, the spool numbers and a
    materials section. The order and names of the lines follow a file written by a plant program (ww3.cad.de, 16.1050-80.pcf), the symbol keys the ISODRAFT reference
    manual of AVEVA, SPOOL-IDENTIFIER the import guide of PypeServer. Check the keys against the configuration of the isometric tool."""
    rows = components(meshes)
    spools(rows)
    mm = lambda p: ' '.join(f'{round(c * 1000, 2) + 0.0:.2f}' for c in p)
    by_line, materials = {}, {}
    for row in rows:
        if row['kind'] == 'bolting':
            continue
        kind = KINDS[row['kind']]
        text = [kind, *(f"    END-POINT {mm(place)} {bore}{f' {joint}' if joint in ('BW', 'FL', 'SC') else ''}" for place, bore, joint in row['ends'])]
        if row['centre']:
            text.append(f"    CENTRE-POINT {mm(row['centre'])}")
        if row['branch']:
            text.append(f"    BRANCH1-POINT {mm(row['branch'][0])} {row['branch'][1]}")
        if row['kind'] in ('bolt', 'support'):
            text.append(f"    CO-ORDS {mm(row['at'])} {row['bore']}")
        if row.get('skey'):
            text.append(f"    SKEY {row['skey']}")
        if row['kind'] == 'bolt':
            bolt = row['bolt']
            text += [f"    BOLT-DIA {bolt['diameter']:g}", f"    BOLT-ITEM-CODE {_code(bolt['number'])}", f"    BOLT-QUANTITY {bolt['quantity']}", f"    BOLT-LENGTH {bolt['length']:g}"]
            materials[_code(bolt['number'])] = bolt['description']
        else:
            text.append(f"    ITEM-CODE {row['code']}")
            materials.setdefault(row['code'], row['description'])
        if row['kind'] == 'bend':
            text.append(f"    ANGLE {round(math.degrees(row['angle']) * 100)}")
        text.append('    FABRICATION-ITEM' if row['spool'] else '    ERECTION-ITEM')      # made in the workshop, or fitted on site
        if row['tag']:
            text.append(f"    TAG {row['tag']}")
        if row['spool']:
            text.append(f"    SPOOL-IDENTIFIER {row['spool']}")
        by_line.setdefault(row['line'] or 'LINE-1', []).extend(text)
    for place, bore, a, b, welded in joints(rows):
        if welded:
            by_line[rows[a]['line'] or rows[b]['line'] or 'LINE-1'] += ['WELD', f'    END-POINT {mm(place)} {bore}', f'    END-POINT {mm(place)} {bore}', '    SKEY WW']
    specs = {str(mesh['run'].get('line') or ''): mesh['run']['lineClass'] for mesh in meshes if isinstance(mesh.get('run'), dict) and mesh['run'].get('lineClass')}
    out = ['ISOGEN-FILES ISOGEN.FLS', 'UNITS-BORE MM', 'UNITS-CO-ORDS MM', 'UNITS-WEIGHT KGS', 'UNITS-BOLT-DIA MM', 'UNITS-BOLT-LENGTH MM']
    for tag, text in sorted(by_line.items()):
        out += [f'PIPELINE-REFERENCE {tag}', '    PROJECT-IDENTIFIER MT', '    AREA A1', *([f'    PIPING-SPEC {specs[tag]}'] if tag in specs else []), *text]
    out.append('MATERIALS')
    for code, words in materials.items():
        out += [f'ITEM-CODE {code}', f'    DESCRIPTION {words}']
    return ('\n'.join(out) + '\n').encode('utf-8')


# ---------------------------------------------------------------- lists
def _csv(head, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(head)
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def spool_list(meshes):
    """CSV: every piece of every spool with its cut length and mass, then what is fitted on site. The welds and mass of a spool stand on its first row."""
    rows = components(meshes)
    made, table, welds = spools(rows), [], {}
    for _, _, a, _, welded in joints(rows):
        if welded:
            welds[rows[a]['spool']] = welds.get(rows[a]['spool'], 0) + 1
    for number, members in made:
        total = sum(row['mass'] for row in members)
        for k, row in enumerate(members):
            table.append([number, row['line'], row['kind'], row['code'], row['bore'], 1, f"{row['length'] * 1000:.1f}" if row['length'] else '', row['description'], f"{row['mass']:.3f}",
                          welds.get(number, 0) if not k else '', f'{total:.3f}' if not k else ''])
    site = {}
    for row in rows:      # like things in one row
        if not row['spool']:
            kind = 'bolt' if row['kind'] == 'bolting' else row['kind']
            found = site.setdefault((row['line'], kind, row['code'], row['bore'], row['tag']), [0, 0.0, row['description'] if row['kind'] != 'bolt' else 'Bolt'])
            found[0], found[1] = found[0] + 1, found[1] + row['mass']
    for (line, kind, code, bore, tag), (count, mass, words) in site.items():
        table.append(['on site', line, kind, code, bore, count, '', f'{tag} {words}'.strip(), f'{mass:.3f}', '', ''])
    return _csv(['spool', 'line', 'piece', 'item_code', 'bore', 'quantity', 'length_mm', 'description', 'mass_kg', 'welds', 'spool_mass_kg'], table)


def support_list(meshes):
    """CSV: the supports of every line, where they stand and how far from the one before."""
    from mtstudio.kernel.geometry_pipefit import line_tags
    tags, rows = line_tags(meshes), []
    for index, mesh in enumerate(meshes):
        part = mesh.get('pipe_part')
        if isinstance(part, dict) and part['kind'] == 'support':
            rows.append((tags.get(index) or '(untagged)', part['station'], part, mesh))
    if not rows:
        raise ValueError('The model has no pipe supports: add Pipes > Supports')
    rows.sort(key=lambda row: row[:2])
    table, before = [], (None, 0.0)
    for line, station, part, mesh in rows:
        table.append([line, part['number'], part['type'], f"{part['outsideDiameter'] * 1000:g}", f'{station * 1000:.1f}', f'{(station - before[1]) * 1000:.1f}' if before[0] == line else '',
                      *(f'{c * 1000:.1f}' for c in part['position']), f"{(mesh.get('volume') or 0) * (mesh.get('density') or 0):.3f}"])
        before = (line, station)
    return _csv(['line', 'support', 'kind', 'pipe_mm', 'along_mm', 'from_last_mm', 'x_mm', 'y_mm', 'z_mm', 'mass_kg'], table)


# ---------------------------------------------------------------- against the line list of a P&ID
COUNTED = {'valves': ('valve',), 'instruments': ('instrument',), 'tees': ('tee', 'olet'), 'elbows': ('bend',), 'flanges': ('flange', 'blind'), 'reducers': ('reducer',), 'caps': ('cap',)}
HEADINGS = 'line, size, from, to, tags, ' + ', '.join(COUNTED)
MEANT = {'line': ('line no', 'line number', 'line tag', 'line id', 'line name'), 'size': ('dn', 'nps', 'nominal size', 'nominal diameter', 'line size', 'pipe size', 'bore'), 'from': ('from equipment', 'start'),
         'to': ('to equipment', 'end'), 'tags': ('tag', 'inline tags', 'valve tags')}      # how line lists of plant programs and spreadsheets call them


def line_rows(rows, source='the line list'):
    """The rows of a table (text cells, headings in one of the first rows) as {heading: text}, one for each line."""
    names = {other: name for name, others in MEANT.items() for other in others}
    read = lambda cell: (lambda word: names.get(word, word))(re.sub(r'[\s._]+', ' ', str(cell or '')).strip(' :').lower())
    for k, row in enumerate(rows[:10]):      # a title or a date may stand above the headings
        heads = [read(cell) for cell in row]
        if 'line' in heads:
            twice = sorted({head for head in heads if head in ('line', 'size', 'from', 'to', 'tags', *COUNTED) and heads.count(head) > 1})
            if twice:
                raise ValueError(f'{source} has two columns for {twice[0]}: keep one')
            found = [{head: str(cell or '').strip() for head, cell in zip(heads, cells) if head} for cells in rows[k + 1:]]
            return [row for row in found if row.get('line')]
    raise ValueError(f'{source} needs a row with the headings, at least line. The ones that are read: {HEADINGS}')


def text_rows(text):
    """The cells of a CSV text; the sign between them is the one its first rows have most of."""
    text = text.lstrip('\ufeff')
    head = '\n'.join([row for row in text.splitlines() if row.strip()][:3])
    return list(csv.reader(io.StringIO(text), delimiter=max((',', ';', '\t'), key=head.count)))


def compare_lines(meshes, text, source='the line list'):
    """CSV: a line list (from a P&ID) against the model: sizes, what each end is connected to, the tags of valves and instruments, and how many fittings."""
    return _csv(COMPARED, compare_rows(meshes, line_rows(text_rows(text), source), source))


COMPARED = ['line', 'what', 'status', 'list', 'model', 'detail']


def compare_rows(meshes, wanted, source='the line list'):
    """The same as rows of COMPARED."""
    from mtstudio.kernel.geometry_pipes import nominal_bore
    if not wanted:
        raise ValueError(f'{source} has no lines under its headings')
    rows, found = components(meshes), {}
    for row in rows:
        if row['line']:
            found.setdefault(row['line'].upper(), []).append(row)
    ports = [(port['position'], str(mesh.get('label') or mesh.get('output_port') or f'part {k + 1}')) for k, mesh in enumerate(meshes) if not isinstance(mesh.get('pipe_part'), dict) and not isinstance(mesh.get('run'), dict)
             for port in mesh.get('ports') or []]
    table, seen = [], set()
    for want in wanted:
        line = want['line']
        if not line:
            continue
        seen.add(line.upper())
        have = found.get(line.upper())
        if not have:
            table.append([line, 'line', 'missing', line, '', 'the line is not in the model'])
            continue
        before = len(table)
        bores = sorted({row['bore'] for row in have if row['kind'] in ('straight', 'bend')}, key=float)
        if want.get('size'):
            asked = {f'{float(part):g}' if part.replace('.', '', 1).isdigit() else nominal_bore(0.0, part) for part in re.split(r'\s*;\s*|\s+/\s+', want['size']) if part}
            if '0' in asked:
                raise ValueError(f"{source}, line {line}: the size {want['size']!r} is not read. Write it as DN50, NPS 2 or 50")
            if asked != set(bores):
                table.append([line, 'size', 'differs', want['size'], ' / '.join(bores), 'nominal bore in millimetres'])
        # the ends of the line that meet something else than the line itself
        places = [place for row in have for place, _, joint in row['ends'] if joint]
        reached = {name for place, name in ports if any(math.dist(place, p) < 1e-3 for p in places)}
        for end in ('from', 'to'):
            if want.get(end) and not any(want[end].upper() in name.upper() for name in reached):
                table.append([line, end, 'missing', want[end], ', '.join(sorted(reached)), f'the line is not connected to {want[end]}'])
        if want.get('tags'):
            asked, has = {tag.strip().upper() for tag in re.split(r'[;/]', want['tags']) if tag.strip()}, {row['tag'].upper() for row in have if row['tag']}
            for tag in sorted(asked - has):
                table.append([line, 'tags', 'missing', tag, '', f'{tag} is not in the line'])
            for tag in sorted(has - asked):
                table.append([line, 'tags', 'extra', '', tag, f'{tag} is not in the list'])
        for heading, kinds in COUNTED.items():
            if want.get(heading, '') != '':
                if not want[heading].isdigit():
                    raise ValueError(f'{source}, line {line}: {heading} must be a whole number, not {want[heading]!r}')
                count = len({(row['index'], id(row)) for row in have if row['kind'] in kinds})
                if count != int(want[heading]):
                    table.append([line, heading, 'differs', want[heading], count, f'the model has {count}'])
        if len(table) == before:
            table.append([line, 'all', 'ok', '', '', 'as in the list'])
    table += [[line, 'line', 'extra', '', line, 'the line is not in the list'] for line in sorted(set(found) - seen)]
    return table
