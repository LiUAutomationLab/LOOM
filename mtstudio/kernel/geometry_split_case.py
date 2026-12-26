"""A form made into the two halves of a case in one step (surfacing audit gap 14): both halves, the lip, its groove and the gap you see are cut by the same parting sheet and the
same skin, so they fit along a seam of any shape."""
from __future__ import annotations


_CORES = []      # [(form, depth, core)]: a changed lip or gap asks for mostly the same ones, at 5 s each on a body of 96 faces


def _core(form, depth):
    """What is left of a form when a layer of `depth` is taken off all round."""
    for known, deep, core in _CORES:
        if deep == depth and known.IsSame(form):
            return core
    core = _made_core(form, depth)
    _CORES[:] = [(form, depth, core), *_CORES[:11]]
    return core


def _made_core(form, depth):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_feature_options import _inside_wall
    from mtstudio.kernel.geometry_wall import _roughly
    from mtstudio.kernel.occ_compat import _cast
    walk, found = TopExp_Explorer(_inside_wall(form, [], depth, ()), TopAbs_SHELL), []
    while walk.More():
        solid = BRepBuilderAPI_MakeSolid(_cast('Shell', walk.Current())).Solid()
        BRepLib.OrientClosedSolid_s(solid)
        found.append(solid)
        walk.Next()
    if len(found) < 2:
        raise ValueError(f'No room is left inside a layer of {depth * 1000:g} mm')
    return min(found, key=_roughly)


def _moved(shape, way, distance):
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.kernel_options import moved_shape
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*(distance * c for c in way)))
    return moved_shape(shape, move)


def _height_over(sheet, way, size):
    """How far a point lies above a sheet, measured along the pull; None where the sheet is not over or under it."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    ray = IntCurvesFace_ShapeIntersector()
    ray.Load(sheet, 1e-7)

    def height(p):
        ray.Perform(gp_Lin(gp_Pnt(*p), gp_Dir(*way)), -4 * size, 4 * size)
        found = [ray.WParameter(k) for k in range(1, ray.NbPnt() + 1)]
        return -min(found, key=abs) if found else None
    return height


def _one_face(sheet, way, form):
    """The sheet over the form as one smooth face, through the same places, the line on the skin among them. A parting sheet made from a line on the skin has that line as an edge, and
    where the skin stands upright that edge, and every copy moved up the pull, runs along the skin within a micron: cutting by them took minutes (2026-12-17). A sheet of one face is
    kept as it is, and so is one that a smooth face cannot follow to 0.01 mm."""
    from math import comb
    import numpy as np
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.Geom import Geom_BezierSurface
    from OCP.gp import gp_Pnt
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_surface_quality import faces, size_of, unique_edges
    from mtstudio.kernel.geometry_wall import _away, _compound, _props, _samples
    from mtstudio.kernel.occ_compat import array2_pnt
    if len(faces(sheet)) == 1:
        return sheet
    way = np.array(way, float)
    across = np.cross(way, (1, 0, 0) if abs(way[0]) < 0.8 else (0, 1, 0))
    across /= np.linalg.norm(across)
    other, height = np.cross(way, across), _height_over(sheet, way, size_of(form))
    skin = np.array([_props(face, u, v)[0] for face in faces(form) for u, v in _samples(face, 4)])
    u, v = skin @ across, skin @ other
    low, size = np.array([u.min(), v.min()]), max(np.ptp(u), np.ptp(v))
    inside, level = [], float(np.mean(skin @ way))
    for a in np.linspace(0, 1, 17):
        for b in np.linspace(0, 1, 17):
            place = (low[0] + a * np.ptp(u)) * across + (low[1] + b * np.ptp(v)) * other + level * way
            h = height(place)
            if h is not None and _within(form, place - h * way):
                inside.append((a * np.ptp(u) / size, b * np.ptp(v) / size, (level - h) / size))
    if len(inside) < 6:
        raise ValueError('The parting sheet does not cut through the form')
    body, rim = _compound(faces(form)), []
    for edge in unique_edges(sheet):
        curve = BRepAdaptor_Curve(edge)
        for share in np.linspace(0, 1, 160):
            p = np.array(curve.Value(curve.FirstParameter() + share * (curve.LastParameter() - curve.FirstParameter())).Coord())
            if _away(p, body) < 2e-5:
                rim.append(((p @ across - low[0]) / size, (p @ other - low[1]) / size, (p @ way) / size))
    rim = [row for k, row in enumerate(rim) if all((row[0] - seen[0]) ** 2 + (row[1] - seen[1]) ** 2 > 1e-5 for seen in rim[:k])]
    if len(rim) < 8:      # several faces, but no line on the skin: cut by it as it is
        return sheet
    known = np.array(inside + rim)
    weight = np.array([0.01] * len(inside) + [1.0] * len(rim))[:, None]      # the middle of the sheet lies in the hollow: there it need only run smoothly
    edge = 0.15
    spans = [np.ptp(side) / size + 2 * edge for side in (u, v)]

    def basis(n, side):
        t = (known[:, side] + edge) / spans[side]
        return np.array([comb(n, i) * t ** i * (1 - t) ** (n - i) for i in range(n + 1)]).T
    for n in (2, 3, 5, 7, 9):      # one patch of the lowest degree that follows it: a surface of many spans made every cut thirty times as slow
        table = np.einsum('ki,kj->kij', basis(n, 0), basis(n, 1)).reshape(len(known), -1)
        calm = [np.eye((n + 1) ** 2)]
        index = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
        for rows in (np.stack([index[:-2], index[1:-1], index[2:]], -1), np.stack([index[:, :-2], index[:, 1:-1], index[:, 2:]], -1)):
            calm.append(sum(w * np.eye((n + 1) ** 2)[rows.reshape(-1, 3)[:, k]] for k, w in enumerate((1.0, -2.0, 1.0))))
        calm = np.concatenate(calm[1:]) * 1e-5      # where nothing is known, past the corners of the form, it runs on evenly
        tall = np.linalg.lstsq(np.concatenate([weight * table, calm]), np.concatenate([weight[:, 0] * known[:, 2], np.zeros(len(calm))]), rcond=None)[0]
        off = np.abs(table @ tall - known[:, 2])[len(inside):].max() * size
        if off > 1e-5:
            continue
        grid = array2_pnt(1, n + 1, 1, n + 1)
        for i in range(n + 1):
            for j in range(n + 1):
                a, b = i / n * spans[0] - edge, j / n * spans[1] - edge
                grid.SetValue(i + 1, j + 1, gp_Pnt(*((low[0] + a * size) * across + (low[1] + b * size) * other + tall[i * (n + 1) + j] * size * way)))
        return BRepBuilderAPI_MakeFace(Geom_BezierSurface(grid), 1e-7).Face()
    return sheet


def flat_sheet(form, origin, normal):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_surface_quality import size_of
    from mtstudio.kernel.geometry_wall import _props, _samples
    from mtstudio.kernel.geometry_surface_quality import faces
    face = faces(form)[0]
    place = _props(face, *_samples(face, 2)[0])[0]
    off = sum((a - b) * c for a, b, c in zip(place, origin, normal))
    half = 2 * size_of(form)
    return BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*(a - off * c for a, c in zip(place, normal))), gp_Dir(*normal)), -half, half, -half, half).Face()


def _nested(form, cores):
    """The layers between a form and its ever smaller cores, as one body whose solids share their skins: no skin meets another, and Open CASCADE took most of a minute to find
    that out when they came to it one by one."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound, TopoDS_Solid
    from mtstudio.kernel.occ_compat import _cast
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    shells = [_cast('Shell', TopExp_Explorer(solid, TopAbs_SHELL).Current()) for solid in (form, *cores)]
    for k, shell in enumerate(shells):
        solid = TopoDS_Solid()
        builder.MakeSolid(solid)
        builder.Add(solid, shell)
        if k + 1 < len(shells):
            builder.Add(solid, shells[k + 1].Reversed())
        builder.Add(out, solid)
    return out


def _cells(layers, sheet, way, whole, height, levels):
    """The pieces of some layers cut by some sheets: all sound, together as large as the whole, and none on both sides of a sheet. A sheet that passes a hair from a
    corner of the skin leaves Open CASCADE with a layer uncut, or turned inside out, and it calls that done; so the sheets are then moved by a hundredth or two of a millimetre."""
    from OCP.BOPAlgo import BOPAlgo_CellsBuilder
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_wall import _compound, _props, _roughly, _samples, _solids
    from mtstudio.kernel.occ_compat import list_of_shape

    def parted(cell):
        tall = [height(_props(face, u, v)[0]) for face in faces(cell) for u, v in _samples(face, 2)]
        tall = [h for h in tall if h is not None]
        return not any(min(tall) < level - 1e-4 and max(tall) > level + 1e-4 for level in levels)
    for shift, near in ((0.0, 0.0), (0.0, 1e-5), (7e-6, 0.0), (-9e-6, 0.0), (1.6e-5, 1e-6), (-1.9e-5, 1e-6), (3.1e-5, 0.0), (-3.4e-5, 0.0)):
        sheets = _compound([_moved(sheet, way, h + shift) if h + shift else sheet for h in levels])
        builder, group = BOPAlgo_CellsBuilder(), list_of_shape()
        group.Append(layers)
        group.Append(sheets)
        builder.SetArguments(group)
        builder.SetNonDestructive(True)
        builder.SetFuzzyValue(near)
        builder.Perform()
        if builder.HasErrors():
            continue
        cells = _solids(builder.GetAllParts())
        sizes = [_roughly(cell) for cell in cells]
        if min(sizes, default=0) > 0 and abs(sum(sizes) - whole) < 0.02 * whole and len(cells) > 1 \
                and all(BRepCheck_Analyzer(cell).IsValid() and parted(cell) for cell in cells):
            return cells
    raise ValueError('The form could not be cut along that sheet: it must reach past the form all round (Parting surface with across does), and may be moved a little')


def split_case(form, sheet, way, wall, lip=0.0, width=0.0, clearance=0.0, seam=0.0, seam_depth=0.0):
    """(the half below the sheet, the half above it): walls `wall` thick, the lower with a lip `lip` high and `width` wide along its inside edge, the upper with the groove for it,
    and a gap `seam` wide, `seam_depth` deep, left to see along the seam. The form is cut once, by every sheet and every inner skin there is, and each piece is given to the
    half it belongs to by its depth under the skin and its height over the seam: cutting one after another, Open CASCADE took nothing away where two skins coincide."""
    from mtstudio.kernel.geometry_surface_quality import faces, size_of
    from mtstudio.kernel.geometry_wall import _away, _compound, _roughly
    if lip and not 0 < width + clearance < wall:
        raise ValueError('The lip and its room must be thinner than the wall')
    if seam and not 0 < seam_depth <= (wall - width - clearance if lip else wall) + 1e-9:
        raise ValueError('The gap at the seam must be no deeper than the wall outside the lip' if lip else 'The gap at the seam must be no deeper than the wall')
    if seam and lip and seam >= lip:
        raise ValueError('The gap at the seam must be narrower than the lip is high, or the light shows through')
    depths = {round(d, 9) for d in (wall, *((wall - width, wall - width - clearance) if lip else ()), *((seam_depth,) if seam else ())) if d > 1e-7}
    levels = {round(h, 9) for h in (0.0, *((lip, lip + clearance) if lip else ()), *((seam,) if seam else ()))}
    smooth = _one_face(sheet, way, form)
    layers = _nested(form, [_core(form, depth) for depth in sorted(depths)])
    skin, height = _compound(faces(form)), _height_over(smooth, way, size_of(form))
    parts = _cells(layers, smooth, way, _roughly(form), height, sorted(levels))

    def belongs(cell):
        p = _inner_place(cell)
        if p is None:
            raise ValueError('A piece of the wall along the seam is too thin to place: change the lip or the gap a little')
        h, depth = height(p), _away(p, skin)
        if h is None:
            raise ValueError('The parting sheet does not reach past the form all round (Parting surface with across does)')
        if depth > wall:
            return None
        if h < 0 or lip and h < lip and depth > wall - width:
            return 'lower'
        if lip and h < lip + clearance and depth > wall - width - clearance or seam and h < seam and depth < seam_depth:
            return None
        return 'upper'
    owners, out = [belongs(cell) for cell in parts], []
    for name in ('lower', 'upper'):
        mine = [cell for cell, owner in zip(parts, owners) if owner == name]
        if not mine:
            raise ValueError('The parting sheet does not cut through the form')
        made = _joined_cells(mine)
        if made is None:
            raise ValueError(f'The {name} half came out in pieces: the sheet must part the form in two, and the lip must be lower than the form')
        out.append(made)
    return tuple(out)


def _joined_cells(cells):
    """Cells of one cut made one solid: they share the very faces between them, so what is left of those that occur once is the outside. None when they do not hang together."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopoDS import TopoDS_Shell, TopoDS_Solid
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_wall import _solids
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    table, seen = indexed_map_of_shape(), {}
    for cell in cells:
        for face in faces(cell):
            seen.setdefault(table.Add(face), []).append(face)
    shell, solid, builder = TopoDS_Shell(), TopoDS_Solid(), BRep_Builder()
    builder.MakeShell(shell)
    for rows in seen.values():
        if len(rows) == 1:
            builder.Add(shell, rows[0])
    if not BRep_Tool.IsClosed_s(shell):
        return None
    shell.Closed(True)
    builder.MakeSolid(solid)
    builder.Add(solid, shell)
    merge = ShapeUpgrade_UnifySameDomain(solid, True, True, False)
    try:
        merge.Build()
        found = _solids(merge.Shape())
    except Exception:      # it could not join the pieces of an edge: the faces stay as they were cut
        found = []
    if len(found) == 1 and BRepCheck_Analyzer(found[0]).IsValid():
        return found[0]
    return solid if BRepCheck_Analyzer(solid).IsValid() else None


def _within(solid, p):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    probe = BRepClass3d_SolidClassifier(solid)
    probe.Perform(gp_Pnt(*p), 1e-7)
    return probe.State() == TopAbs_IN


def _inner_place(cell):
    """A point well inside a cell: half way along the longest chord found square to its faces."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_wall import _props, _samples
    ray, best = IntCurvesFace_ShapeIntersector(), None
    ray.Load(cell, 1e-8)
    ordered = sorted(faces(cell), key=_area, reverse=True)
    for some, fine in ((ordered[:4], 3), (ordered, 5), (ordered, 11)):      # a thin sliver may need every face asked closely
        for face in some:
            for u, v in _samples(face, fine):
                p, n, _ = _props(face, u, v)
                if n is None:
                    continue
                ray.Perform(gp_Lin(gp_Pnt(*p), gp_Dir(*(-c for c in n))), 1e-7, 1e3)
                if ray.NbPnt():
                    far = min(ray.WParameter(k) for k in range(1, ray.NbPnt() + 1))
                    place = tuple(a - b * far / 2 for a, b in zip(p, n))
                    if (best is None or far > best[0]) and _within(cell, place):
                        best = (far, place)
        if best:
            break
    return best and best[1]


def _area(face):
    from mtstudio.kernel.geometry_surface_recipes import area
    return area(face)
