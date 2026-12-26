"""Assembly, weldment and sheet-metal content of a drawing (MT_DRAWINGS.md section 7).

Built on what the fabrication sheet already computed (`bom_groups`, the frame cut list, the weld properties, the sheet-metal
flat pattern), now as tables and views of the sheet engine so they are placed, checked and exported like everything else:

- **Assembly** (more than one distinct part): a bill of materials table, and a numbered balloon on the front view for every
  line of it (the checker's rule: every BOM line has a balloon);
- **Weldment** (frame members, welds): the cut list and a weld table (process, size, length);
- **Sheet metal**: the flat pattern of each part drawn with its bend lines, and tables that fully state it: the outline's
  corners, the holes (Ø and position) and the bends (direction, angle, inside radius, position), all from the flat's own
  lower-left corner. Arcs in the outline are not stated yet and are reported as unchecked."""
import math

BOM_WIDTHS = [11.0, 11.0, 78.0, 36.0, 16.0]
BALLOON_RADIUS = 4.5


def _fit(text, limit):
    text = str(text)
    return text if len(text) <= limit else text[:limit - 1] + '...'


def _words(name):
    """An output's name as words: rearWheel -> Rear wheel, hosesAndCables -> Hoses and cables."""
    import re
    spaced = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', str(name)).lower()
    return spaced[:1].upper() + spaced[1:]


def handedness(meshes):
    """+1 or -1: which hand a body (or a set of bodies) is, so a part and its mirror image are told apart; 0 for a body that is its
    own mirror image (symmetric about a plane through its centre). Read from the vertices: the principal axes, each turned to point
    where the body leans (its third moment along the axis), make a frame whose determinant is the body's hand. A rotated copy keeps
    it, a mirrored copy flips it (RoadBike drawings, F40: left and right parts counted as one line)."""
    import numpy
    points = []
    for mesh in meshes:
        v = numpy.asarray(mesh.get('vertices') or (), dtype=float)
        if v.size:
            points.append(v.reshape(-1, 3))
    if not points:
        return 0
    v = numpy.vstack(points)
    v = v - v.mean(axis=0)
    scale = numpy.abs(v).max() or 1.0
    v = v / scale
    values, vectors = numpy.linalg.eigh(v.T @ v / len(v))
    if min(abs(values[1] - values[0]), abs(values[2] - values[1])) < 1e-6 * max(values[2], 1e-12):
        return 0                       # two equal principal moments (a round part): no frame to read a hand from
    axes = []
    for k in range(3):
        axis = vectors[:, k]
        skew = float(((v @ axis) ** 3).mean())
        if abs(skew) < 1e-5:
            return 0                   # symmetric along this axis: the body is its own mirror image
        axes.append(axis if skew > 0 else -axis)
    return 1 if numpy.linalg.det(numpy.array(axes)) > 0 else -1


def component_groups(meshes):
    """A general assembly drawing's bill of materials: one line per component, the assembly output a body came out of (frame, fork,
    rear wheel ...), identical components counted (two tyres, two pedals: same parts, same volume, same materials). An output that is
    a bag of bought items (fasteners, hoses and cables: every body has a part number, a stock or a wire name) is listed item by item.
    Same shape as bom_groups: [(key, row)] with key[4] the material(s), key[5] (part number, description, '') and row['parts'] the
    indices of the line's bodies (the first one carries the balloon). RoadBike drawings: a 232-body bike as 135 part lines did not fit."""
    from mtstudio.kernel.geometry_export import bom_groups
    outputs = {}
    for index, mesh in enumerate(meshes):
        if 'Weld size' in (mesh.get('properties') or {}):
            continue
        outputs.setdefault(str(mesh.get('output_port') or mesh.get('label') or 'part').split('[')[0], []).append(index)
    lines = {}
    for output, indices in outputs.items():
        # bought items carry a part number (screws) or a wire name (hoses, cables); a weldment's members carry a stock and are made, not bought
        bought = all(any((meshes[i].get('properties') or {}).get(k) for k in ('Part number', 'Wire')) for i in indices)
        if bought and len(indices) > 1 and len({meshes[i].get('label') for i in indices}) > 1:
            for key, row in bom_groups([meshes[i] for i in indices]):          # each distinct bought item its own line
                wire = (meshes[indices[row['parts'][0]]].get('properties') or {}).get('Wire')
                number, description, extra = key[5]
                key = ('bought', '', round(row['volume'], 9), () if number else key[3], key[4], (number, wire or description, extra))   # a part number names it: its tilt in the world (the box size) does not split it   # one screw size on one line, whichever component it holds
                line = lines.setdefault(key, {'quantity': 0, 'volume': row['volume'], 'size': row['size'], 'density': row['density'], 'parts': []})
                line['quantity'] += row['quantity']
                line['parts'] += [indices[p] for p in row['parts']]
            continue
        volume = sum(meshes[i].get('volume', 0.0) for i in indices)
        mass = sum(meshes[i].get('volume', 0.0) * (meshes[i].get('density') or 0.0) for i in indices)
        materials = sorted({meshes[i].get('material') or '' for i in indices} - {''})
        numbers = tuple(sorted({str((meshes[i].get('properties') or {}).get('Part number', '')) for i in indices} - {''}))
        # a mirror image is its own line, and so is a part with its own part number (a left pedal: same shape, left-hand thread)
        signature = (round(volume, 9), len(indices), tuple(materials), handedness([meshes[i] for i in indices]), numbers)
        key = (signature, '', round(volume, 9), (), ', '.join(materials) if len(materials) < 3 else f'{materials[0]} and others', (numbers[0] if len(numbers) == 1 and all((meshes[i].get('properties') or {}).get('Part number') for i in indices) else '', _words(output), ''))
        same = next((k for k in lines if k[0] == signature), None)          # an identical component already listed: count it there
        if same is not None:
            row = lines.pop(same)
            row['quantity'] += 1
            words = same[5][1].split(' ', 1)              # Rear tyre and Front tyre are one line: Tyre
            plain = words[1][:1].upper() + words[1][1:] if len(words) == 2 and words[0] in ('Rear', 'Front', 'Left', 'Right', 'Upper', 'Lower') else same[5][1]
            lines[same[:5] + ((same[5][0], plain, ''),)] = row
            continue
        lines[key] = {'quantity': 1, 'volume': volume, 'size': (), 'density': mass / volume if volume else 0.0, 'parts': list(indices)}
    return list(lines.items())


def bom_table(meshes, groups, limit=34):
    """limit: the most lines set on the sheet (a general assembly's components bill takes more: it is the sheet's main table)."""
    rows = []
    for number, (key, row) in enumerate(groups, 1):
        part, description, _ = key[5]
        if part:
            label = part + (f' - {description}' if description else '')
        else:                            # a part named with SetProperty Name and no part number is listed by its name alone
            label = description or _words(key[0] or 'part')      # else by the output it is, never by the step it was made with ('boolean difference')
        mass = row['volume'] * row['quantity'] * (row['density'] or 0.0)
        rows.append((str(number), str(row['quantity']), _fit(label, 44), _fit(key[4] or '-', 15), f'{mass:.3g}' if mass else ''))
    unknown = sum(row['quantity'] for _, row in groups if not row['density'])
    note = [('', '', f'{unknown} part{"s have" if unknown > 1 else " has"} no material: not in the mass', '', '')] if unknown and any(row['density'] for _, row in groups) else []
    if len(rows) > limit:
        more = len(rows) - limit
        rows = rows[:limit] + [('', '', f'... and {more} more lines (see the bill of materials file)', '', '')]
    return {'title': 'BILL OF MATERIALS', 'columns': ('ITEM', 'QTY', 'PART', 'MATERIAL', 'KG'), 'rows': rows + note, 'widths': BOM_WIDTHS,
            'left': [False, False, True, True, False], 'role': 'bom', 'feature': 'bill of materials'}


MAX_INTERFACE_CHECKS = 600    # pairs whose boxes are near each other that are measured exactly; more than this are left out, nearest boxes last
ROWS_PER_GROUP = 28           # a long interface table is set in side-by-side groups of this many rows
NEAR = 0.02                    # metres: parts closer than this have a gap worth stating


def _placements(spec):
    """The mates in a part's build, each with the placements applied after it: [(mate spec, [outer transform specs, outermost first])].
    The chain is followed through transforms (`base`), the primary operand of a boolean (`a`) and the wrappers that keep the part in place
    (`solid`); a boolean's tool is not part of the placement."""
    found, outer = [], []
    while isinstance(spec, dict):
        if spec.get('op') == 'transform':
            if spec.get('kind') == 'mate':
                found.append((spec, list(outer)))
            outer.append(spec)
            spec = spec.get('base')
        elif spec.get('op') == 'boolean':
            spec = spec.get('a')
        elif isinstance(spec.get('solid'), dict):
            spec = spec['solid']
        else:
            break
    return found


def _carried(point, axis, outer):
    """A point and a direction of the mate carried through the transforms that move the part afterwards (innermost of them first)."""
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _trsf_of
    for spec in reversed(outer):
        trsf = _trsf_of(spec)
        q = gp_Pnt(*point).Transformed(trsf)
        v = gp_Vec(*axis).Transformed(trsf)
        point, axis = [q.X(), q.Y(), q.Z()], [v.X(), v.Y(), v.Z()]
        length = math.sqrt(sum(c * c for c in axis)) or 1.0
        axis = [c / length for c in axis]
    return point, axis


def mate_records(meshes, groups):
    """The mates that placed the parts of an assembly (a part's frame put on its parent's frame, then slid `offset` along the shared axis and
    turned by `angle`): [{'number' (the part's balloon), 'point' (on the parent), 'axis', 'offset', 'angle'}] in metres and radians. A mate
    anywhere in a part's chain is read; its point and axis are carried through any move, turn or placement applied to the part afterwards,
    so they are where the part ended up. These are quantities of the model that define how a part meets its neighbour."""
    number_of = {}
    for number, (key, row) in enumerate(groups, 1):
        for index in row['parts']:
            number_of[index] = number
    records = []
    for index, mesh in enumerate(meshes):
        if index not in number_of:
            continue
        for spec, outer in _placements(mesh.get('build')):
            try:
                point, axis = _carried(list(spec['to_origin']), list(spec['to_axis']), outer)
            except Exception:
                continue
            records.append({'number': number_of[index], 'point': point, 'axis': axis,
                            'offset': float(spec.get('offset') or 0.0), 'angle': float(spec.get('angle') or 0.0)})
    unique, seen = [], set()
    for record in records:                    # identical parts mated the same way are one statement
        key = (record['number'], round(record['offset'], 9), round(record['angle'], 9))
        if key not in seen:
            seen.add(key)
            unique.append(record)
    return unique


def interface_table(meshes, groups, mates=(), memo=None):
    """How the parts of an assembly meet (the interface between them), from the solids themselves: for each pair of bill-of-materials
    lines, `contact` when they touch, `interference` with the overlapping volume when they overlap (an error of the assembly), or
    `gap d mm` when they are less than 20 mm apart. Returns (table or None, [warnings]). Lines are named by their balloon numbers.
    `memo` (a dict kept with the geometry, drawing_sheet.geometry_store) remembers each pair's measurement between sheets."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_kernel import shape_of
    mate_rows = [(str(m['number']), 'mate', f'offset {m["offset"] * 1000:g} mm, turned {math.degrees(m["angle"]):g} deg') for m in mates]
    if len(groups) < 2:
        return ({'title': 'INTERFACES', 'columns': ('A', 'B', 'MEETING'), 'rows': mate_rows, 'widths': [10.0, 14.0, 66.0], 'left': [False, True, True],
                 'role': 'interfaces', 'feature': 'interfaces between parts'} if mate_rows else None), []
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    shapes = {}
    for number, (key, row) in enumerate(groups, 1):
        try:
            shapes[number] = shape_of(meshes[row['parts'][0]])
        except (ValueError, KeyError):
            pass
    rows, warnings = [], []
    numbers = sorted(shapes)
    boxes = {}
    for number in numbers:                   # only parts whose boxes come within NEAR of each other can meet: the rest are not measured at all
        box = Bnd_Box()
        BRepBndLib.Add_s(shapes[number], box)
        box.SetGap(NEAR / 2)
        boxes[number] = box
    candidates = sorted(((a, b) for i, a in enumerate(numbers) for b in numbers[i + 1:] if not boxes[a].IsOut(boxes[b])),
                        key=lambda pair: boxes[pair[0]].Distance(boxes[pair[1]]))
    if len(candidates) > MAX_INTERFACE_CHECKS:      # the pairs whose boxes are closest are measured first
        warnings.append(f'{len(candidates)} pairs of parts are near each other: the {MAX_INTERFACE_CHECKS} nearest are measured, the rest are not listed')
        candidates = candidates[:MAX_INTERFACE_CHECKS]
    def measure(sa, sb):                     # (distance, overlapping volume or None), or None when Open CASCADE fails
        try:
            distance = true_distance(sa, sb).Value()
            if distance >= 1e-6:             # apart: no overlap to measure
                return distance, None
            props = GProp_GProps()
            from mtstudio.kernel.occ_compat import volume_properties
            volume_properties(tuned_boolean(BRepAlgoAPI_Common, sa, sb).Shape(), props)
            return distance, props.Mass()
        except Exception:
            return None

    def measured(sa, sb):                    # remembered per pair of shapes: the same parts meet the same way on every sheet
        if memo is None:
            return measure(sa, sb)
        key = (hash(sa), hash(sb))
        for kept_a, kept_b, value in memo.get(key, ()):
            if kept_a.IsEqual(sa) and kept_b.IsEqual(sb):
                return value
        value = measure(sa, sb)
        memo.setdefault(key, []).append((sa, sb, value))       # holding the shapes keeps the match exact
        return value

    for a, b in candidates:
        value = measured(shapes[a], shapes[b])
        if value is None or value[0] > NEAR:
            continue
        distance, overlap = value
        relation = f'gap {distance * 1000:.2f} mm'
        threaded = any(_fastener(meshes[groups[n - 1][1]['parts'][0]]) for n in (a, b))
        if overlap is not None and overlap > 1e-12 and threaded:
            relation = 'threaded'            # a screw's thread in its tapped hole (modelled at the tap drill): the joint, not a clash
        elif overlap is not None:
            if overlap > 1e-12:
                relation = f'interference {overlap * 1e9:.1f} mm3'
                warnings.append(f'Parts {a} and {b} overlap by {overlap * 1e9:.1f} mm3: check the assembly')
            else:
                relation = 'contact'
        rows.append((str(a), str(b), relation))
    order = lambda r: (0 if r[2].startswith('interference') else 1 if r[2] in ('contact', 'threaded') else 2, float(r[2].split()[1]) if r[2].startswith('gap') else 0.0)
    rows = [*sorted(rows, key=order), *mate_rows]        # the closest pairs first: interference, then contact, then gaps small to large
    if not rows:
        return None, warnings
    return {'title': 'INTERFACES', 'columns': ('A', 'B', 'MEETING'), 'rows': rows, 'widths': [10.0, 14.0, 66.0], 'left': [False, True, True],
            'per_row': max(1, -(-len(rows) // ROWS_PER_GROUP)), 'role': 'interfaces', 'feature': 'interfaces between parts'}, warnings


def _measured_length(mesh):
    """A member's length when it carries no Cut length (a tube made with Hollow tube or a cylinder): the longest side of its
    oriented bounding box, in the cut list's own form ('547.0 mm'). '' when the shape cannot be measured."""
    try:
        from OCP.Bnd import Bnd_OBB
        from OCP.BRepBndLib import BRepBndLib
        from mtstudio.kernel.geometry_kernel import shape_of
        box = Bnd_OBB()
        BRepBndLib.AddOBB_s(shape_of(mesh), box, True, True, False)
        return f'{2 * max(box.XHSize(), box.YHSize(), box.ZHSize()) * 1000:.1f} mm'
    except Exception:
        return ''


SLIVER_MM = 2.0     # a weld bead shorter than this is a fragment of a seam the weld search split, not a weld to call out


def _sliver(record):
    try:
        return float(str(record.get('Weld length', '')).split()[0]) < SLIVER_MM
    except (ValueError, IndexError):
        return False


def _fastener(mesh):
    """A bought fastener (a screw from the hardware modules): its thread sits in a tapped hole, so its overlap there is not a clash."""
    properties = mesh.get('properties') or {}
    return bool(properties.get('Standard')) or str(properties.get('Part number', '')).startswith(('ISO', 'DIN', 'ASME'))


def _finish_of(record):
    contour = CONTOURS.get(str(record.get('Weld contour', '')).strip().lower(), '')
    letter = str(record.get('Weld finish', '')).strip().lower()[:1]
    return f"{contour} {letter.upper() if letter in FINISHES else ''}".strip()


def _weld_lines_table(lines):
    """The weld table of a drawing: number (the W number beside the symbol), how many, what and how long, and the parts each joins."""
    rows, marks = [], any(_finish_of(welds[0]['properties']) for welds in lines.values())
    for number, welds in lines.items():
        first = welds[0]
        kind, _ = weld_kind(first['type'])
        rows.append((f'W{number}', str(len(welds)), WELD_NAMES.get(kind, kind), _fit(first['process'] or 'weld', 14), first['size'], first['length'] + (' all round' if first['all_round'] else ''),
                     _fit(first['joins'] or '-', 36)) + ((_finish_of(first['properties']) or '-',) if marks else ()))
    return {'title': 'WELDS', 'columns': ('WELD', 'QTY', 'TYPE', 'PROCESS', 'SIZE', 'LENGTH', 'JOINS') + (('FINISH',) if marks else ()),
            'widths': [14.0, 11.0, 24.0, 22.0, 18.0, 38.0, 60.0] + ([24.0] if marks else []), 'left': [False, False, True, True, False, False, True] + ([True] if marks else []),
            'rows': rows, 'role': 'welds', 'feature': 'weld table'}


def weldment_tables(meshes):
    from mtstudio.kernel.geometry_frame import plain_ends
    from mtstudio.kernel.same_shape import group_same
    from mtstudio.kernel.geometry_weld_lines import welds_of
    members, welds, alike, lines = {}, {}, {}, {}
    cuts = {}
    if any(str((m.get('properties') or {}).get('Stock', '')).startswith('Tube') and not m.get('members') for m in meshes):
        try:                                  # the end cuts of tube members, read from their centre lines (drawing_weldment)
            from mtstudio.kernel.drawing_weldment import end_cuts, member_axes
            cuts = end_cuts(member_axes(meshes))
        except Exception:
            cuts = {}
    for index, mesh in enumerate(meshes):
        props = mesh.get('properties') or {}
        # a frame fused into one solid carries a record per member and weld; a solid that is only one has its own properties
        for record in mesh.get('members') or ([props] if 'Stock' in props and 'Weld size' not in props else []):
            length = record.get('Cut length') or _measured_length(mesh)
            if not length:
                continue
            ends = record.get('End cuts') or cuts.get((mesh.get('properties') or {}).get('Name') or mesh.get('label'), '')
            key = (str(record['Stock']), str(length), plain_ends(ends))
            if record.get('Plate') and not mesh.get('members'):      # a plate by its blank, not by its longest side
                key = (key[0], str(record['Plate']).rsplit(' x ', 1)[0] + ' mm', key[2])
            alike.setdefault(key, []).append((index, None if mesh.get('members') else mesh))      # a record of a fused frame has no body of its own
        if 'Weld size' in props and not mesh.get('welds'):      # a bead that is a body: welds_of has its number and the parts it joins
            continue
        for record in mesh.get('welds') or ():
            if _sliver(record):
                continue
            kind, known = weld_kind(record.get('Weld type'))
            contour = CONTOURS.get(str(record.get('Weld contour', '')).strip().lower(), '')
            letter = str(record.get('Weld finish', '')).strip().lower()[:1]
            finish = f'{contour} {letter.upper()}'.strip() if letter in FINISHES or not letter else contour
            key = (str(record.get('Process', '') or 'weld'), WELD_NAMES.get(kind, kind), str(record['Weld size']), str(record.get('Weld length', '')),
                   finish if (contour or letter in FINISHES) else '')
            welds[key] = welds.get(key, 0) + 1
    for weld in welds_of(meshes):
        if not _sliver({'Weld length': weld['length']}) and not meshes[weld['beads'][0]].get('welds'):
            lines.setdefault(weld['number'], []).append(weld)
    for (stock, length, ends), items in alike.items():      # bars that read the same are one line only when they are the same part (audit TR-022)
        for number, (how, same) in enumerate(group_same(items)):
            label = f"{ends} ({how}{'' if number < 2 else f' {number}'})".strip() if how else ends
            members[(stock, length, label)] = same
    tables = []
    if members:
        from mtstudio.kernel.cut_items import item_numbers, item_text
        numbers = item_numbers(meshes)      # the numbers of the parts list and its balloons (audit TR-025); a frame fused into one body has lines of its own
        own = len(set(numbers.values())) < 2
        rows = [(str(k) if own else item_text(parts, numbers) or '-', str(len(parts)), _fit(stock, 40), length, _fit(ends or '-', 58))
                for k, ((stock, length, ends), parts) in enumerate(sorted(members.items()), 1)]
        with_ends = any(key[2] for key in members)      # END CUTS: the copes and mitres (RoadBike frame, findings F42)
        tables.append({'title': 'CUT LIST', 'columns': ('ITEM', 'QTY', 'STOCK', 'LENGTH') + (('END CUTS',) if with_ends else ()),
                       'widths': [16.0, 11.0, 66.0, 34.0] + ([86.0] if with_ends else []), 'left': [False, False, True, False] + ([True] if with_ends else []),
                       'rows': [row if with_ends else row[:4] for row in rows], 'role': 'cutlist',
                       'feature': 'cut list'})
    if lines:
        tables.append(_weld_lines_table(lines))
    if welds:
        with_marks = any(key[4] for key in welds)                # the finish column appears only when some weld has a contour or a finish
        tables.append({'title': 'WELDS', 'columns': ('QTY', 'TYPE', 'PROCESS', 'SIZE', 'LENGTH') + (('FINISH',) if with_marks else ()),
                       'widths': [11.0, 28.0, 24.0, 22.0, 24.0] + ([26.0] if with_marks else []),
                       'left': [False, True, True, False, False] + ([True] if with_marks else []),
                       'rows': [(str(n), kind, _fit(process, 14), size, length) + ((finish or '-',) if with_marks else ())
                                for (process, kind, size, length, finish), n in sorted(welds.items())],
                       'role': 'welds', 'feature': 'weld table'})
    return tables


WELD_KINDS = {'fillet': 'fillet', 'square': 'square', 'butt': 'square', 'i': 'square', 'square butt': 'square', 'square groove': 'square',
              'i butt': 'square', 'v': 'v', 'vee': 'v', 'single v': 'v', 'v butt': 'v', 'v groove': 'v', 'bevel': 'bevel', 'single bevel': 'bevel',
              'half v': 'bevel', 'bevel groove': 'bevel', 'u': 'u', 'single u': 'u', 'u butt': 'u', 'u groove': 'u', 'j': 'j', 'single j': 'j',
              'j butt': 'j', 'j groove': 'j', 'plug': 'plug', 'slot': 'plug', 'spot': 'spot', 'seam': 'seam', 'surface': 'surface'}
WELD_NAMES = {'fillet': 'fillet', 'square': 'square butt', 'v': 'V butt', 'bevel': 'single bevel', 'u': 'U butt', 'j': 'J butt', 'plug': 'plug',
              'spot': 'spot', 'seam': 'seam', 'surface': 'surface joint'}
CONTOURS = {'flush': 'flush', 'convex': 'convex', 'concave': 'concave'}
FINISHES = {'c': 'chipping', 'g': 'grinding', 'm': 'machining', 'p': 'peening', 'r': 'rolling', 'h': 'hammering'}      # ISO 2553 letters
WELD_LETTER = {'fillet': 'z', 'square': 's', 'v': 's', 'bevel': 's', 'u': 's', 'j': 's', 'plug': 'd', 'spot': 'd', 'seam': 'c', 'surface': 's'}


def weld_kind(text):
    """The ISO 2553 basic symbol for a `Weld type` property ('fillet' when it is not given). (kind, True) when the name is known, else (name, False)."""
    raw = str(text or 'fillet').strip().lower()
    name = ' '.join(raw.replace('-', ' ').replace('_', ' ').split())
    if name.endswith(' weld'):                         # "fillet weld", "spot weld": the same type
        name = name[:-5]
    if name.startswith('groove '):                     # what Groove weld writes: "groove 60 deg V", "groove square"
        name = name.split()[-1]
    return (WELD_KINDS[name], True) if name in WELD_KINDS else (raw, False)


def draw_contour(out, contour, finish, x, y, sign, width, size, role, narrow):
    """The supplementary symbol over a weld symbol (ISO 2553): a flush line, a convex or a concave arc, on the side of the symbol away from
    the reference line, with the finishing method's letter beside it. (x, y) is the symbol's foot on the line, `width` its width."""
    if contour:
        top = y + sign * (size + 0.8)
        if contour == 'flush':
            out.line((x, top), (x + width, top), narrow, 'dimension', role)
        else:
            bulge = 0.9 if contour == 'convex' else -0.9
            steps = [(x + width * k / 8, top + sign * bulge * math.sin(math.pi * k / 8)) for k in range(9)]
            out.polyline(steps, narrow, 'dimension', role)
    if finish:
        out.text((x + width + 0.8, y + sign * (size + 0.8) - (0.0 if sign > 0 else 2.4)), finish.upper(), 2.5, 'dimension', role)


def draw_weld_symbol(out, kind, x, y, sign, size, role, narrow):
    """The basic weld symbol (ISO 2553) with its reference-line point at (x, y): `sign` is -1 on the arrow side (below the line) and +1 on the
    other side. `size` is the symbol's height in mm. Returns its width."""
    h = size
    up = lambda dy: y + sign * dy
    line = lambda a, b: out.line(a, b, narrow, 'dimension', role, part='shelf')
    if kind == 'fillet':
        out.polygon([(x, y), (x + h, y), (x, up(h))], 'dimension', role)
        return h + 1.5
    if kind == 'square':
        line((x, y), (x, up(h)))
        line((x + 1.4, y), (x + 1.4, up(h)))
        return 3.0
    if kind == 'v':
        line((x, up(h)), (x + h / 2, y))
        line((x + h / 2, y), (x + h, up(h)))
        return h + 1.5
    if kind == 'bevel':
        line((x, y), (x, up(h)))
        line((x, y), (x + h, up(h)))
        return h + 1.5
    if kind in ('u', 'j'):                    # the groove opens towards the reference line and rounds off at the far end
        r = h / 2 if kind == 'u' else h * 0.6
        cy = y + sign * (h - r)
        bottom = lambda cx, a: (cx + r * math.cos(math.radians(a)), cy + sign * r * -math.sin(math.radians(a)))
        if kind == 'u':
            out.polyline([(x, y), (x, cy), *[bottom(x + r, a) for a in range(190, 351, 20)], (x + h, cy), (x + h, y)], narrow, 'dimension', role)
        else:                                  # J: a square edge on one side, a curved one on the other
            line((x, y), (x, up(h)))
            out.polyline([(x + h, y), (x + h, cy), *[bottom(x + h - r, a) for a in range(360, 269, -15)]], narrow, 'dimension', role)
        return h + 1.5
    if kind == 'surface':                      # a bond over a face: two level lines
        line((x, up(0.35 * h)), (x + h, up(0.35 * h)))
        line((x, up(0.75 * h)), (x + h, up(0.75 * h)))
        return h + 1.5
    if kind == 'plug':
        out.rect(x, min(y, up(h)), x + h, max(y, up(h)), narrow, 'dimension', role)
        return h + 1.5
    if kind == 'spot':
        out.circle((x + h / 2, y), h / 2, narrow, 'dimension', role)
        return h + 1.5
    if kind == 'seam':
        out.circle((x + h / 2, y), h / 2, narrow, 'dimension', role)
        line((x, y + h / 2), (x + h, y + h / 2))
        line((x, y - h / 2), (x + h, y - h / 2))
        return h + 1.5
    return 0.0


def weld_records(meshes):
    """Every weld of the model: [{'process', 'size', 'length', 'at' (model point or None)}], from the beads' own properties or from the
    records a fused frame carries."""
    from mtstudio.kernel.geometry_weld_lines import welds_of
    out, whole = [], {}
    for weld in welds_of(meshes):      # the beads that close a loop are one weld, shown at the first of them
        for place, index in enumerate(weld['beads']):
            whole[index] = weld if place == 0 else None
    for index, mesh in enumerate(meshes):
        if whole.get(index, 1) is None:
            continue
        weld = whole.get(index)
        props = mesh.get('properties') or {}
        if weld and len(weld['beads']) > 1:
            props = {**props, 'Weld length': weld['length']}
        if weld and weld['all_round']:
            props = {**props, 'All around': 'yes'}
        bounds = mesh.get('bounds')
        centre = [(bounds[0] + bounds[3]) / 2, (bounds[1] + bounds[4]) / 2, (bounds[2] + bounds[5]) / 2] if bounds else None
        for record in mesh.get('welds') or ([{**props, 'at': centre}] if 'Weld size' in props else []):
            if _sliver(record):
                continue
            kind, known = weld_kind(record.get('Weld type'))
            side = str(record.get('Weld side', 'arrow') or 'arrow').strip().lower()
            out.append({'process': str(record.get('Process', '') or 'weld'), 'size': str(record['Weld size']),
                        'number': weld['number'] if weld and not mesh.get('welds') else None, 'length': str(record.get('Weld length', '')), 'at': record.get('at'), 'kind': kind, 'known': known,
                        'side': side if side in ('arrow', 'other', 'both') else 'arrow',
                        'contour': CONTOURS.get(str(record.get('Weld contour', '')).strip().lower()),
                        'finish': str(record.get('Weld finish', '')).strip().lower()[:1] if str(record.get('Weld finish', '')).strip().lower()[:1] in FINISHES else None,
                        'all_around': str(record.get('All around', '')).strip().lower() in ('yes', 'true', 'on', '1'),
                        'field': str(record.get('Field weld', '')).strip().lower() in ('yes', 'true', 'on', '1')})
    return out


# ---------------------------------------------------------------- flat patterns
def _arc_points(centre, radius, start, end, step=4.0):
    a0, a1 = math.radians(start), math.radians(end)
    if a1 < a0:
        a1 += 2 * math.pi
    count = max(2, int(math.degrees(a1 - a0) / step) + 1)
    return [(centre[0] + radius * math.cos(a0 + (a1 - a0) * k / count), centre[1] + radius * math.sin(a0 + (a1 - a0) * k / count)) for k in range(count + 1)]


def flat_patterns(meshes):
    """The flat pattern of every sheet-metal part: [{'letter', 'label', 'extent' (metres, from the lower-left corner), 'prims'
    (mm, from that corner), 'tables', 'unchecked'}]. Empty when the model has no sheet-metal parts."""
    from mtstudio.kernel.geometry_sheet import _flat_drawing, _parts
    flats = []
    for number, (label, mesh) in enumerate(_parts(meshes), 1):
        try:
            prims = _flat_drawing(mesh)
        except Exception:
            continue
        points = []
        for p in prims:
            if p[0] in ('line', 'bend'):
                points += [p[1], p[2]]
            elif p[0] == 'circle':
                points += [(p[1][0] - p[2], p[1][1] - p[2]), (p[1][0] + p[2], p[1][1] + p[2])]
            elif p[0] == 'arc':
                points += _arc_points(p[1], p[2], p[3], p[4])
        if not points:
            continue
        x0, y0 = min(q[0] for q in points), min(q[1] for q in points)
        x1, y1 = max(q[0] for q in points), max(q[1] for q in points)
        shift = lambda q: (q[0] - x0, q[1] - y0)
        moved = []
        for p in prims:
            if p[0] in ('line', 'bend'):
                moved.append((p[0], shift(p[1]), shift(p[2])) + tuple(p[3:]))
            elif p[0] == 'circle':
                moved.append(('circle', shift(p[1]), p[2]))
            elif p[0] == 'arc':
                moved.append(('arc', shift(p[1]), p[2], p[3], p[4]))
        letter = f'F{number}'
        flats.append({'letter': letter, 'label': label, 'extent': (0.0, 0.0, (x1 - x0) / 1000, (y1 - y0) / 1000), 'prims': moved,
                      'size_mm': (x1 - x0, y1 - y0), **_flat_tables(letter, label, moved)})
    return flats


def _arc_ends(p):
    centre, radius, a0, a1 = p[1], p[2], math.radians(p[3]), math.radians(p[4])
    return ((centre[0] + radius * math.cos(a0), centre[1] + radius * math.sin(a0)),
            (centre[0] + radius * math.cos(a1), centre[1] + radius * math.sin(a1)))


def _loops(prims, tolerance=1e-3):
    """The closed outlines the lines and arcs of a flat pattern make: [[(x, y, R)]] and the number of open chains. Each vertex says
    the radius of the arc that reaches it from the previous vertex (0 for a straight edge)."""
    segments = []
    for p in prims:
        if p[0] == 'line':
            segments.append((p[1], p[2], 0.0))
        elif p[0] == 'arc':
            a, b = _arc_ends(p)
            segments.append((a, b, p[2]))
    near = lambda u, v: math.dist(u, v) <= tolerance
    used, loops, open_chains = [False] * len(segments), [], 0
    for first in range(len(segments)):
        if used[first]:
            continue
        used[first] = True
        a, b, radius = segments[first]
        vertices, end = [(a[0], a[1], 0.0), (b[0], b[1], radius)], b
        while not near(end, a):
            for k, (u, v, rad) in enumerate(segments):
                if used[k]:
                    continue
                if near(u, end) or near(v, end):
                    used[k] = True
                    end = v if near(u, end) else u
                    vertices.append((end[0], end[1], rad))
                    break
            else:
                break
        if near(end, a) and len(vertices) >= 3:
            closing = vertices.pop()[2]          # the last vertex is the first again: its radius is the closing edge's
            vertices[0] = (vertices[0][0], vertices[0][1], closing)
            loops.append(vertices)
        else:
            open_chains += 1
    return loops, open_chains


def _area(loop):
    return 0.5 * sum(loop[i][0] * loop[(i + 1) % len(loop)][1] - loop[(i + 1) % len(loop)][0] * loop[i][1] for i in range(len(loop)))


def _flat_tables(letter, label, prims):
    loops, open_chains = _loops(prims)
    loops.sort(key=lambda loop: -abs(_area(loop)))
    tables, unchecked = [], []

    def loop_table(title, loop, role):
        has_arc = any(v[2] for v in loop)
        rows = [(round(v[0], 3), round(v[1], 3)) + ((round(v[2], 3) if v[2] else '-',) if has_arc else ()) for v in loop]
        columns = ('x', 'y', 'R') if has_arc else ('x', 'y')
        return {'title': title, 'columns': columns, 'rows': rows, 'role': role, 'feature': f'flat pattern {letter}',
                **({'widths': [22.0, 22.0, 18.0], 'per_row': 1} if has_arc else {})}
    if loops:
        tables.append(loop_table(f'FLAT PATTERN {letter} OUTLINE (mm)', loops[0], f'flat:{letter}:outline'))
        for number, loop in enumerate(loops[1:], 1):
            tables.append(loop_table(f'FLAT PATTERN {letter} CUTOUT {number} (mm)', loop, f'flat:{letter}:cutout{number}'))
    if open_chains:
        unchecked.append('an outline of the flat pattern that does not close (not stated yet)')
    holes = [p for p in prims if p[0] == 'circle']
    if holes:
        tables.append({'title': f'FLAT PATTERN {letter} HOLES (mm)', 'columns': ('Ø', 'x', 'y'), 'widths': [20.0, 22.0, 22.0],
                       'rows': [(round(2 * p[2], 3), round(p[1][0], 3), round(p[1][1], 3)) for p in holes], 'per_row': 1,
                       'role': f'flat:{letter}:holes', 'feature': f'flat pattern {letter}'})
    bends = [p for p in prims if p[0] == 'bend']
    if bends:
        rows = []
        for number, p in enumerate(bends, 1):
            a, b = p[1], p[2]
            at = f'x {a[0]:.3f}' if abs(a[0] - b[0]) < 1e-6 else f'y {a[1]:.3f}' if abs(a[1] - b[1]) < 1e-6 else f'{a[0]:.2f},{a[1]:.2f}'
            angle = f'{p[4]:g}' if len(p) > 5 else ''             # what a reader needs to fold the blank again: how far, and the inside radius
            radius = f'R{p[5]:g}' if len(p) > 5 else ''
            rows.append((str(number), str(p[3]).upper() if len(p) > 3 else '', angle, radius, at))
        tables.append({'title': f'FLAT PATTERN {letter} BENDS', 'columns': ('BEND', 'DIR', 'ANGLE', 'RADIUS', 'AT'), 'widths': [14.0, 14.0, 16.0, 16.0, 34.0],
                       'left': [False, False, False, False, True],
                       'rows': rows, 'role': f'flat:{letter}:bends', 'feature': f'flat pattern {letter}'})
    return {'tables': tables, 'unchecked': unchecked}


def draw_flat(out, flat, rect, scale, narrow, wide, role):
    """The flat pattern in `rect` (paper mm, lower-left origin), `scale` paper mm per mm of pattern: outline, holes, bend lines
    (thin chain lines) and its title."""
    place = lambda q: (rect[0] + q[0] * scale, rect[1] + q[1] * scale)
    for p in flat['prims']:
        if p[0] == 'line':
            out.line(place(p[1]), place(p[2]), wide, 'visible', role)
        elif p[0] == 'bend':
            out.line(place(p[1]), place(p[2]), narrow, 'tangent', role, line_type='chain')
        elif p[0] == 'circle':
            out.circle(place(p[1]), p[2] * scale, wide, 'visible', role)
        elif p[0] == 'arc':
            out.polyline([place(q) for q in _arc_points(p[1], p[2], p[3], p[4])], wide, 'visible', role)
    out.text(((rect[0] + rect[2]) / 2, rect[1] - 9.0), f'FLAT PATTERN {flat["letter"]}', 5.0, 'text', role + ':label', anchor='middle', bold=True)


# ---------------------------------------------------------------- balloons
def _ring_slots(rect, offset, spacing, frame_rect, obstacles):
    """Balloon spots on a ring `offset` mm round `rect`, `spacing` apart, clear of the obstacles and inside the frame."""
    x0, y0, x1, y1 = rect[0] - offset, rect[1] - offset, rect[2] + offset, rect[3] + offset
    perimeter = 2 * ((x1 - x0) + (y1 - y0))
    count = int(perimeter // spacing)
    fx0, fy0, fx1, fy1 = frame_rect
    r = BALLOON_RADIUS + 1.0
    slots = []
    for k in range(count):
        d = k * perimeter / count
        for length, start, step in (((x1 - x0), (x0, y0), (1, 0)), ((y1 - y0), (x1, y0), (0, 1)),
                                    ((x1 - x0), (x1, y1), (-1, 0)), ((y1 - y0), (x0, y1), (0, -1))):
            if d <= length:
                point = (start[0] + step[0] * d, start[1] + step[1] * d)
                break
            d -= length
        inside = fx0 + 4 + r <= point[0] <= fx1 - 4 - r and fy0 + 4 + r <= point[1] <= fy1 - 4 - r
        if inside and not any(o[0] - r < point[0] < o[2] + r and o[1] - r < point[1] < o[3] + r for o in obstacles):
            slots.append(point)
    return slots


def _ring_balloons(view, pins, frame_rect, obstacles):
    """Balloons all round the view (a big assembly: 36 lines do not fit one column beside it). The pins and the free spots are
    each taken in order round the view's centre and matched in that order, at the rotation that keeps the leaders shortest, so
    leaders do not cross. None when no ring up to 60 mm out has room."""
    spacing = 2 * BALLOON_RADIUS + 2.0
    cx, cy = (view.rect[0] + view.rect[2]) / 2, (view.rect[1] + view.rect[3]) / 2
    angle = lambda p: math.atan2(p[1] - cy, p[0] - cx)
    for offset in (22.0, 30.0, 40.0, 50.0, 60.0):         # past the overall sizes, which sit 8 mm out with their text
        slots = _ring_slots(view.rect, offset, spacing, frame_rect, obstacles)
        if len(slots) < len(pins):
            continue
        slots.sort(key=angle)
        ordered = sorted(pins, key=lambda item: angle(item[1]))
        m, n = len(slots), len(ordered)
        best = None
        for shift in range(m):
            chosen = [slots[(shift + int(i * m / n)) % m] for i in range(n)]
            cost = sum(math.dist(c, pin[1]) for c, pin in zip(chosen, ordered))
            if best is None or cost < best[0]:
                best = (cost, chosen)
        return [(number, pin, spot) for (number, pin), spot in zip(ordered, best[1])]
    return None


def place_balloons(frames, meshes, groups, frame_rect, keep_out, obstacles=(), view=None, moved=None, taken=()):
    """A balloon for every line of the bill of materials, in a column beside the front view (or all round it when a column has no
    room: `obstacles` are the other views and the tables), each with a leader to its part:
    ([(role, circle centre, number, leader start, leader end)], zones, rows). rows are redraw-report rows.
    `view` puts them on that view instead (an exploded view), `moved` {mesh index: offset} is where each part was moved to there."""
    view = view or next((f for f in frames.values() if f.kind == 'view' and f.direction == 'front'), None) or \
        next((f for f in frames.values() if f.kind == 'view'), None)
    if view is None:
        return [], [], [{'feature': f'BOM item {n}', 'quantity': 'balloon', 'status': 'missing', 'view': None, 'role': None,
                         'detail': 'no view to put the balloon on'} for n in range(1, len(groups) + 1)]
    fx0, fy0, fx1, fy1 = frame_rect
    pins = []
    for number, (key, row) in enumerate(groups, 1):
        if number in taken:                  # it has one placed by hand
            continue
        bounds = meshes[row['parts'][0]].get('bounds') or [0.0] * 6
        centre = ((bounds[0] + bounds[3]) / 2, (bounds[1] + bounds[4]) / 2, (bounds[2] + bounds[5]) / 2)
        shift = (moved or {}).get(row['parts'][0], (0.0, 0.0, 0.0))
        centre = tuple(centre[k] + shift[k] for k in range(3))
        pins.append((number, view.paper(view.local(centre))))
    spacing = 2 * BALLOON_RADIUS + 3.0
    x = view.rect[0] - 14.0
    side = -1
    if x - BALLOON_RADIUS < fx0 + 4:
        x, side = view.rect[2] + 14.0, 1
    placed, last = [], -1e9
    for number, (px, py) in sorted(pins, key=lambda item: item[1][1]):
        y = max(py, last + spacing, fy0 + 8)
        placed.append((number, px, py, y))
        last = y
    if not placed:
        return [], [], []
    overflow = placed[-1][3] - (fy1 - 8) if placed else 0
    blocked = [*obstacles, keep_out]
    r = BALLOON_RADIUS + 1.0
    column_hits = any(o[0] - r < x < o[2] + r and o[1] - r < y - max(overflow, 0) < o[3] + r for o in blocked for *_, y in placed)
    if overflow > 0 or column_hits:          # no room for one column: all round the view
        ring = _ring_balloons(view, pins, frame_rect, blocked)
        if ring is not None:
            items, zones, rows = [], [], []
            for number, (px, py), (bx, by) in ring:
                role = f'balloon:{number}'
                dx, dy = px - bx, py - by
                length = math.hypot(dx, dy) or 1.0
                items.append((role, (bx, by), number, (bx + dx / length * BALLOON_RADIUS, by + dy / length * BALLOON_RADIUS), (px, py)))
                zones.append((bx - BALLOON_RADIUS - 1, by - BALLOON_RADIUS - 1, bx + BALLOON_RADIUS + 1, by + BALLOON_RADIUS + 1))
                rows.append({'feature': f'BOM item {number}', 'quantity': 'balloon', 'status': 'shown', 'view': view.id, 'role': role,
                             'detail': 'numbered as in the bill of materials'})
            return items, zones, rows
    items, zones, rows = [], [], []
    for number, px, py, y in placed:
        y -= max(overflow, 0)
        role = f'balloon:{number}'
        items.append((role, (x, y), number, (x - side * BALLOON_RADIUS, y), (px, py)))
        zones.append((x - BALLOON_RADIUS - 1, y - BALLOON_RADIUS - 1, x + BALLOON_RADIUS + 1, y + BALLOON_RADIUS + 1))
        rows.append({'feature': f'BOM item {number}', 'quantity': 'balloon', 'status': 'shown', 'view': view.id, 'role': role,
                     'detail': 'numbered as in the bill of materials'})
    return items, zones, rows
