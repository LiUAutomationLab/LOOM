"""Work package P15, Insert options: a STEP file in more units (cm, in, ft) and drawn Y-up (as many mesh and game tools write it) turned to
MT's Z-up on the way in; a circuit board's copper and silk-screen layers from their Gerber files, and its surface finish. The options are added to the existing operation (EXTENDS), so every saved model keeps its result."""

STEP_SCALE = {'cm': 0.01, 'in': 0.0254, 'ft': 0.3048}      # metres per file unit, beyond the m and mm importStep reads itself
UP_AXES = ('z', 'y')


def _step_wrap(impl):
    def run(raw):
        unit = str(raw.get('unit') or 'm').strip().lower()
        up = str(raw.get('upAxis') or 'z').strip().lower()
        if up not in UP_AXES:
            raise ValueError('upAxis must be z (the file is Z-up, as MT) or y (the file is Y-up: it is turned so its Y becomes Z)')
        scale = STEP_SCALE.get(unit)
        result = impl({**raw, 'unit': 'm'} if scale else raw)
        if not scale and up == 'z':
            return result      # as before: the build spec is unchanged
        from mtstudio.kernel.geometry_kernel import _transformed
        k = scale or 1.0
        # Y-up to Z-up: a quarter turn about X takes the file's +Y to +Z (x, y, z) -> (x, -z, y)
        rows = [[k, 0.0, 0.0], [0.0, 0.0, -k], [0.0, k, 0.0]] if up == 'y' else [[k, 0.0, 0.0], [0.0, k, 0.0], [0.0, 0.0, k]]
        return _transformed(result, kind='frame', matrix=[row + [0.0] for row in rows])
    return run


# ---------------------------------------------------------------- circuit board layers: copper and silk screen from their Gerber files
PCB_LAYERS = (('copper', 'top', 'copperThickness'), ('copperBottom', 'bottom', 'copperThickness'), ('silk', 'top', 'silkThickness'),
              ('silkBottom', 'bottom', 'silkThickness'), ('mask', 'top', 'maskThickness'), ('maskBottom', 'bottom', 'maskThickness'))
PCB_FINISHES = ('', 'HASL', 'lead-free HASL', 'ENIG', 'OSP', 'immersion silver', 'immersion tin', 'hard gold')
MAX_PIECES = 5000


def _arc_points(a, b, centre, clockwise, step_deg=10.0):
    import math
    r = math.dist(a, centre)
    t0, t1 = math.atan2(a[1] - centre[1], a[0] - centre[0]), math.atan2(b[1] - centre[1], b[0] - centre[0])
    sweep = (t1 - t0) % (2 * math.pi) if not clockwise else -((t0 - t1) % (2 * math.pi))
    if abs(sweep) < 1e-9:
        sweep = -2 * math.pi if clockwise else 2 * math.pi
    n = max(2, int(abs(math.degrees(sweep)) / step_deg) + 1)
    return [(centre[0] + r * math.cos(t0 + sweep * k / n), centre[1] + r * math.sin(t0 + sweep * k / n)) for k in range(1, n + 1)]


def parse_gerber_artwork(text, *, polarity=False):
    """The drawn artwork of a Gerber RS-274X copper or silk layer (millimetres): [('disc', x, y, r) | ('poly', [(x, y), ...])]. Flashes (D03)
    of circle, rectangle, obround and polygon apertures; strokes (D01) of a circle aperture as a band with round ends (a rectangle aperture
    strokes a band with square ends); regions (G36 .. G37) as filled polygons; arcs (G02, G03) followed in 10 degree steps."""
    import math
    import re
    decimals, scale = 6, 1.0
    found = re.search(r'%FS[LT]?[AI]?X(\d)(\d)Y(\d)(\d)\*%', text)
    if found:
        decimals = int(found[2])
    if re.search(r'%MOIN\*%', text):
        scale = 25.4
    apertures, current, mode, region, outline = {}, None, 'G01', False, []
    x = y = 0.0
    pieces = []
    clear = False

    def band(a, b, width, round_ends):
        length = math.dist(a, b)
        if length < 1e-9:
            pieces.append(('disc', a[0], a[1], width / 2))
            return
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = -uy * width / 2, ux * width / 2
        extra = 0.0 if round_ends else width / 2
        a2, b2 = (a[0] - ux * extra, a[1] - uy * extra), (b[0] + ux * extra, b[1] + uy * extra)
        pieces.append(('poly', [(a2[0] + nx, a2[1] + ny), (b2[0] + nx, b2[1] + ny), (b2[0] - nx, b2[1] - ny), (a2[0] - nx, a2[1] - ny)]))
        if round_ends:
            pieces.extend([('disc', a[0], a[1], width / 2), ('disc', b[0], b[1], width / 2)])

    for extended, block in re.findall(r'%([^%]*)%|([^%*]+)\*', text):
        if extended:
            if 'LPC*' in extended:
                clear = True
            elif 'LPD*' in extended:
                clear = False
            for definition in re.findall(r'ADD(\d+)([A-Z]\w*),([\d.Xx]+)', extended):
                sizes = [float(v) * scale for v in re.split('[Xx]', definition[2]) if v]
                apertures[int(definition[0])] = (definition[1], sizes)
            continue
        first_piece = len(pieces)
        block = block.strip()
        if not block:
            continue
        if 'G36' in block:
            region, outline = True, []
        if 'G37' in block:
            if len(outline) >= 3:
                pieces.append(('poly', outline))
            region, outline = False, []
        for code in re.findall(r'G0?([1-3])(?!\d)', block):
            mode = 'G0' + code
        select = re.search(r'(?<![\d])D(\d{2,})', block)
        if select and int(select[1]) >= 10:
            current = apertures.get(int(select[1]))
        coords = dict((k, int(v) / 10 ** decimals * scale) for k, v in re.findall(r'([XYIJ])([+-]?\d+)', block))
        op = re.search(r'D0?([123])(?!\d)', block)
        if not coords and not op:
            continue
        nx_, ny_ = coords.get('X', x), coords.get('Y', y)
        what = op[1] if op else '1' if coords else None
        if what == '1':
            path = [(nx_, ny_)] if mode == 'G01' else _arc_points((x, y), (nx_, ny_), (x + coords.get('I', 0.0), y + coords.get('J', 0.0)), mode == 'G02')
            if region:
                if not outline:
                    outline.append((x, y))
                outline.extend(path)
            elif current:
                kind, sizes = current
                start = (x, y)
                for end in path:
                    band(start, end, sizes[0], kind != 'R')
                    start = end
        elif what == '2' and region:
            if len(outline) >= 3:
                pieces.append(('poly', outline))
            outline = [(nx_, ny_)]
        elif what == '3' and current:
            kind, sizes = current
            if kind == 'C' or kind == 'P':
                pieces.append(('disc', nx_, ny_, sizes[0] / 2))
            elif sizes:
                w, h = sizes[0], sizes[1] if len(sizes) > 1 else sizes[0]
                if kind == 'O':      # an obround: a band along its long side with round ends
                    long_x = w >= h
                    half = (abs(w - h)) / 2
                    band((nx_ - half, ny_) if long_x else (nx_, ny_ - half), (nx_ + half, ny_) if long_x else (nx_, ny_ + half), min(w, h), True)
                else:
                    pieces.append(('poly', [(nx_ - w / 2, ny_ - h / 2), (nx_ + w / 2, ny_ - h / 2), (nx_ + w / 2, ny_ + h / 2), (nx_ - w / 2, ny_ + h / 2)]))
        x, y = nx_, ny_
        if polarity and clear:
            for i in range(first_piece, len(pieces)):
                pieces[i] = ('clear_' + pieces[i][0], *pieces[i][1:])
        if len(pieces) > MAX_PIECES:
            raise ValueError(f'The layer has more than {MAX_PIECES} pads and tracks: MT models a board for its enclosure, not for its copper')
    if not pieces:
        raise ValueError('The Gerber layer draws nothing (no flashes, strokes or regions)')
    return pieces


def _pcb_wrap(impl):
    def run(raw):
        result = impl(raw)
        layers = []
        for name, side, thickness_name in PCB_LAYERS:
            if str(raw.get(name) or '').strip():
                from mtstudio.kernel.ops.make import GERBER, _library_file
                from mtstudio.kernel.geometry_kernel import _num
                default = 0.000035 if thickness_name == 'copperThickness' else 0.00002
                thickness = _num(raw.get(thickness_name) or default, thickness_name, positive=True)
                text = _library_file(raw[name], GERBER + ('.gtl', '.gbl', '.gto', '.gts', '.gbs', '.gtp', '.gbp'), f'{name} Gerber').read_text(encoding='utf-8', errors='replace')
                layers.append({'side': side, 'thickness': thickness, 'pieces': parse_gerber_artwork(text, polarity=name.startswith('mask')),
                               'name': name})
        finish = str(raw.get('finish') or '').strip()
        if finish and finish not in PCB_FINISHES:
            raise ValueError('finish must be one of: ' + ', '.join(f for f in PCB_FINISHES if f))
        if not layers and not finish:
            return result      # as before
        from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
        if layers:
            board = result
            base = spec_of(board)
            result = _carry(native_solid({'op': 'p15_pcb_layers', 'base': base, 'layers': layers, 'board': base['thickness']}), board)
            result['properties'] = dict(result.get('properties') or {})
        properties = dict(result.get('properties') or {})
        if layers:
            properties['Layers'] = ', '.join(f"{layer['name']} ({len(layer['pieces'])} pieces, {layer['thickness'] * 1e6:g} um)" for layer in layers)
        if finish:
            properties['Finish'] = finish
        result['properties'] = properties
        return result
    return run


def artwork_face(piece, z=0.0):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
    mm = 0.001
    if piece[0].endswith('disc'):
        if piece[3] <= 0:
            return None
        wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(piece[1] * mm, piece[2] * mm, z), gp_Dir(0, 0, 1)), piece[3] * mm)).Edge()).Wire()
    else:
        polygon = BRepBuilderAPI_MakePolygon()
        for px, py in piece[1]:
            polygon.Add(gp_Pnt(px * mm, py * mm, z))
        polygon.Close()
        if not polygon.IsDone():
            return None
        wire = polygon.Wire()
    face = BRepBuilderAPI_MakeFace(wire, True)
    return face.Face() if face.IsDone() else None


def _make_pcb_layers(s):
    """The board with its copper and silk artwork standing on it: each layer's pads, tracks and regions extruded by the layer's thickness
    from the board's top (or down from its bottom), the silk on the copper, all fused into the board."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    from mtstudio.kernel.geometry_thread import _place
    from mtstudio.kernel.occ_compat import list_of_shape
    mm = 0.001
    board = build_shape(s['base'])
    surface, tools = {'top': s['board'], 'bottom': 0.0}, list_of_shape()
    copper = {layer['side']: layer['thickness'] for layer in s['layers'] if layer['name'].startswith('copper')}
    mask = {layer['side']: layer['thickness'] for layer in s['layers'] if layer['name'].startswith('mask')}
    for layer in s['layers']:
        side = layer['side']
        # copper stands on the board; silk stands on the board too, as high as the copper and its own thickness above (so it sits on the
        # copper where they overlap and never floats above bare board)
        is_mask = layer['name'].startswith('mask')
        silk = layer['name'].startswith('silk')
        thickness = layer['thickness'] + (copper.get(side, 0.0) if silk or is_mask else 0.0) + (mask.get(side, 0.0) if silk else 0.0)
        z = surface[side] if side == 'top' else surface[side] - thickness
        if is_mask:
            # Positive mask artwork describes openings in the coating.
            coating = build_shape({**s['base'], 'thickness': thickness, 'parts': []})
            coating = _place(coating, [0, 0, z], [0, 0, 1])
            full_coating = coating
        for piece in layer['pieces']:
            face = artwork_face(piece, z)
            if face is not None:
                feature = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, thickness)).Shape()
                if is_mask:
                    if piece[0].startswith('clear_'):
                        coating = _boolean_shape('union', coating, _boolean_shape('intersection', full_coating, feature))
                    else:
                        coating = _boolean_shape('difference', coating, feature)
                else:
                    tools.Append(feature)
        if is_mask and not coating.IsNull():
            tools.Append(coating)
    arguments = list_of_shape()
    arguments.Append(board)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(arguments)
    fuse.SetTools(tools)
    fuse.SetRunParallel(True)
    fuse.Build()
    if not fuse.IsDone():
        raise ValueError('The copper and silk layers could not be joined to the board')
    unify = ShapeUpgrade_UnifySameDomain(fuse.Shape(), True, True, False)
    unify.Build()
    return _single_solid(unify.Shape(), 'Circuit board')


BUILDERS = {'p15_pcb_layers': _make_pcb_layers}


# ---------------------------------------------------------------- inserted mesh: a crease angle for its shading
def creased(vertices, triangles, angle):
    """The mesh with its vertices split where the triangles round them bend by more than `angle` (radians): the view smooths the shading
    only across shared vertices, so edges sharper than the crease angle show sharp and gentler ones smooth. Same triangles, same shape."""
    import math
    normals = []
    for a, b, c in triangles:
        u = [vertices[b][i] - vertices[a][i] for i in range(3)]
        v = [vertices[c][i] - vertices[a][i] for i in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        size = math.sqrt(sum(x * x for x in n)) or 1.0
        normals.append([x / size for x in n])
    limit = math.cos(angle)
    around = {}
    for index, triangle in enumerate(triangles):
        for vertex in triangle:
            around.setdefault(vertex, []).append(index)
    out_vertices, out_triangles = [], [list(t) for t in triangles]
    for vertex, faces in around.items():
        groups = []      # smoothing groups round the vertex: a triangle joins a group when it bends less than the angle from one of its members
        for face in faces:
            joined = [g for g in groups if any(sum(p * q for p, q in zip(normals[face], normals[other])) >= limit for other in g)]
            merged = [face] + [f for g in joined for f in g]
            groups = [g for g in groups if g not in joined] + [merged]
        for group in groups:
            out_vertices.append(list(vertices[vertex]))
            for face in group:
                corner = list(triangles[face]).index(vertex)
                out_triangles[face][corner] = len(out_vertices) - 1
    return out_vertices, out_triangles


def _mesh_wrap(impl):
    def run(raw):
        result = impl(raw)
        import math
        angle = float(raw.get('creaseAngle') or 0.0)
        if not angle:
            return result      # as before: shading smooth across every shared vertex
        if not 0 < angle <= math.pi:
            raise ValueError('creaseAngle must be between 0 and 180 degrees (0: smooth everywhere)')
        surface = dict(result['surface'])
        surface['vertices'], surface['triangles'] = creased(surface['vertices'], surface['triangles'], angle)
        surface['crease_angle_deg'] = math.degrees(angle)
        return {**result, 'surface': surface}
    return run


EXTENDS = {
    'importStep': ({'upAxis': 'String'}, _step_wrap),
    'insertMesh': ({'creaseAngle': 'Angle'}, _mesh_wrap),
    'pcbFromGerber': ({'copper': 'String', 'copperBottom': 'String', 'silk': 'String', 'silkBottom': 'String', 'copperThickness': 'Length',
                       'silkThickness': 'Length', 'mask': 'String', 'maskBottom': 'String', 'maskThickness': 'Length', 'finish': 'String'}, _pcb_wrap),
}
