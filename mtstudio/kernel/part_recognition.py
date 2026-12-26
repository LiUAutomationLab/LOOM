"""How a part is made, and how we know: one answer for the Build table, the route, the cost and the footprint (Production, 2026-12-24).

In this order:
  1. what the MT code says: the part's Process property, the project folder it lives in (Parts/Bought, Parts/Fasteners), a standard part, and the tool
     it was drawn with (Sheet Metal, a structural member, a plate);
  2. its shape and material: a metal part that is flat with one thickness is cut from sheet, one with the same section along its length is sawn from
     bar, one with one thickness and bends is bent from sheet (bent_sheet), wood goes to boards and bars, plastic is printed or moulded;
  3. otherwise it is `unclear`: a person chooses. A guess that is not sure is never shown as an answer.
"""
from __future__ import annotations

import math
import re
from typing import NamedTuple

STATED, GUESSED, CHOOSE = 'stated', 'guessed', 'choose'
# the words a Process property may hold -> the process whose steps and cost it takes; 'other' is a way of making with no steps of its own yet
WORDS = (('bought', r'bought|purchas|buy|off the shelf|standard part|catalog'), ('board', r'board|panel saw'),
         ('sheet', r'sheet|laser|water ?jet|plasma|punch|bent|folded|stamp|pressed'), ('frame', r'frame|saw|cut to length|bar\b|tube'),
         ('machined', r'machin|mill|cnc|turn|lathe|drill'), ('printed', r'print|additive'), ('moulded', r'mou?ld'), ('other', r'other|cast|forg|weld|hand'))
LABELS = {'sheet': 'Cut from sheet', 'frame': 'Sawn from bar', 'board': 'Sawn from board', 'machined': 'Machined', 'printed': '3D printed', 'moulded': 'Moulded',
          'bought': 'Bought', 'other': 'Other', 'unclear': 'Choose a process'}
WOOD = re.compile(r'wood|oak|walnut|maple|pine\b|spruce|birch|beech|\bash\b|cedar|hickory|balsa|bamboo|mdf|clt|ebony|chipboard|particle ?board', re.I)
POLYMERS = ('abs', 'pla', 'petg', 'nylon', 'pa12', 'polyprop', 'polycarb', 'polyeth', 'tpu', 'asa', 'pom', 'pmma', 'hdpe', 'ldpe', 'pvc', 'peek', 'pet')
METALS = ('steel', 'alumin', 'brass', 'bronze', 'copper', 'titan', 'iron', 'magnes', 'zinc')
FLAT_RATIO = 4.0        # flat: at least this many times wider than thick
BAR_RATIO = 3.0         # a bar: at least this many times longer than its section
LEAST_FILL = 0.1        # a metal part that fills less of its box than this is hardly milled from a block


class Recognised(NamedTuple):
    process: str        # sheet, frame, board, machined, printed, moulded, bought, other or unclear
    how: str            # stated, guessed or choose
    why: str
    form: dict | None = None      # the shape found, for the stock: see form_of
    said: str = ''      # the word the MT code uses, when it states the process


def _faces(shape):
    """[(area, 'plane' or 'side' or '', direction, a point on it, face)]: side is a surface drawn along one direction (a cylinder, an extrusion)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    found, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face, props = occ_face(explorer.Current()), GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        surface, kind, way = BRepAdaptor_Surface(face), '', None
        if surface.GetType() == GeomAbs_Plane:
            kind, way = 'plane', surface.Plane().Axis().Direction()
        elif surface.GetType() == GeomAbs_Cylinder:
            kind, way = 'side', surface.Cylinder().Axis().Direction()
        elif surface.GetType() == GeomAbs_SurfaceOfExtrusion:
            kind, way = 'side', surface.Direction()
        centre = props.CentreOfMass()
        found.append((abs(props.Mass()), kind, (way.X(), way.Y(), way.Z()) if way else None, (centre.X(), centre.Y(), centre.Z()), face))
        explorer.Next()
    return found


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sizes_along(shape, way):
    """(size along `way`, the two sizes across it, larger first) in metres."""
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.ops.make import oriented_box
    turn = gp_Trsf()
    turn.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*way)))
    laid = shape.Moved(TopLoc_Location(turn))
    along = 2 * oriented_box(laid, False)[2][2]
    _, axes, half = oriented_box(shape)      # turned with the part: the sizes across are the stock's, not those of the model's axes
    across = [2 * h for axis, h in zip(axes, half) if abs(_dot(axis, way)) < 0.02]
    if len(across) != 2:
        box = oriented_box(laid, False)[2]
        across = [2 * box[0], 2 * box[1]]
    return along, max(across), min(across)


def form_of(shape, volume=None):
    """{'kind': 'flat' or 'bar', 'length', 'width', 'thickness' (mm), 'round', 'solid', 'cut_mm', 'pierces'} of a part with the same outline all along
    one direction, else None. Holes and small chamfers do not count against it; a step, a pocket or a bend does."""
    faces = _faces(shape)
    whole = sum(face[0] for face in faces)
    if not whole:
        return None
    ways = []
    for area, kind, way, _, _ in sorted(faces, key=lambda face: -face[0]):
        if way and not any(abs(_dot(way, other)) > 0.9999 for other in ways):
            ways.append(way)
        if len(ways) == 6:
            break
    best = None
    for way in ways:
        levels = [_dot(centre, way) for _, kind, other, centre, _ in faces if kind == 'plane' and abs(_dot(other, way)) > 0.9999]
        if len(levels) < 2 or max(levels) - min(levels) < 1e-7:
            continue
        low, high = min(levels), max(levels)
        fits, ends = 0.0, []
        for area, kind, other, centre, face in faces:
            if not kind:
                continue
            turned = abs(_dot(other, way))
            if kind == 'side' and turned > 0.9999 or kind == 'plane' and turned < 1e-4:
                fits += area
            elif kind == 'plane' and turned > 0.9999 and min(abs(_dot(centre, way) - low), abs(_dot(centre, way) - high)) < 1e-6:
                fits += area
                ends.append((area, face, abs(_dot(centre, way) - high) < 1e-6))
        share = fits / whole
        if share < 0.8:
            continue
        along, wide, narrow = _sizes_along(shape, way)
        if abs(along - (high - low)) > 1e-5:
            continue
        if along * FLAT_RATIO <= narrow and share >= 0.9:
            sizes = (wide, narrow, along)
            kind = 'flat'
        elif along >= BAR_RATIO * wide:
            sizes = (along, wide, narrow)
            kind = 'bar'
        else:
            continue
        # a long flat strip is both: more than ten times longer than wide reads as a bar
        rank = share + (0.5 if kind == 'bar' and along >= 10 * wide or kind == 'flat' and wide < 10 * narrow else 0.0)
        if best is None or rank > best[0]:
            best = (rank, kind, sizes, ends, way)
    if best is None:
        return None
    _, kind, sizes, ends, way = best
    across = sizes[0] * sizes[1] if kind == 'flat' else sizes[1] * sizes[2]
    around = abs(sizes[1] - sizes[2]) < 1e-5 and kind == 'bar' and not any(face[1] == 'plane' and abs(_dot(face[2], way)) < 1e-4 and face[0] > 0.02 * whole for face in faces)
    depth = sizes[2] if kind == 'flat' else sizes[0]
    filled = (volume or 0.0) / (across * depth * (math.pi / 4 if around else 1.0)) if across * depth else 0.0
    out = {'kind': kind, 'length': sizes[0] * 1000, 'width': sizes[1] * 1000, 'thickness': sizes[2] * 1000, 'round': around, 'solid': filled > 0.6}
    if kind == 'flat':
        out['cut_mm'], out['pierces'], out['holes_mm'] = _outline([face for _, face, top in ends if top])
    return out


def _outline(faces):
    """(length in mm, count, diameters of the round holes in mm) of the loops round the faces of a flat part: what is cut, and one pierce for each."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Circle
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    length, count, holes = 0.0, 0, []
    for face in faces:
        explorer, loops = TopExp_Explorer(face, TopAbs_WIRE), []
        while explorer.More():
            props = GProp_GProps()
            BRepGProp.LinearProperties_s(explorer.Current(), props)
            edges, circles = TopExp_Explorer(explorer.Current(), TopAbs_EDGE), set()
            while edges.More():
                curve = BRepAdaptor_Curve(occ_edge(edges.Current()))
                circles.add(round(curve.Circle().Radius() * 2000, 3) if curve.GetType() == GeomAbs_Circle else 0)
                edges.Next()
            loops.append((props.Mass() * 1000, circles.pop() if len(circles) == 1 else 0))
            length, count = length + props.Mass() * 1000, count + 1
            explorer.Next()
        holes += [across for _, across in sorted(loops)[:-1] if across]      # the longest loop is the outline
    return length, count, sorted(holes)


def _form(mesh):
    from mtstudio.kernel.geometry_kernel import shape_of
    try:
        return form_of(shape_of(mesh), mesh.get('volume'))
    except (ValueError, KeyError, TypeError, RuntimeError):
        return None


def _bent_form(mesh):
    """{'kind': 'bent', 'thickness', 'bends', 'cut_mm', 'pierces', 'holes_mm', 'why'} of a plain solid that is one bent sheet, else None. The length of
    the cut is the area of its narrow sides over the thickness: all the skin less the two faces of the plate."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.bent_sheet import bent_sheet
    from mtstudio.kernel.geometry_kernel import shape_of
    try:
        shape = shape_of(mesh)
        found = bent_sheet(shape, mesh.get('volume'))
        if not found.sheet or not mesh.get('volume'):
            return None
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(shape, props)
    except (ValueError, KeyError, TypeError, RuntimeError):
        return None
    thick, cuts = found.sheet['thickness'], found.sheet['cuts']
    return {'kind': 'bent', 'thickness': thick * 1000, 'bends': len(found.sheet['bends']), 'cut_mm': max(0.0, (props.Mass() - 2 * mesh['volume'] / thick) / thick * 1000),
            'pierces': 1 + len(cuts) + found.sheet['other_cuts'], 'holes_mm': sorted(2000 * cut['radius'] for cut in cuts), 'why': found.why}


def in_bought_folder(path) -> str:
    """'Bought' or 'Fasteners' when a file of the library is in that folder of a project's Parts, else ''."""
    folder = re.search(r'[./]Parts[./](Bought|Fasteners)[./]', str(path or ''), re.I)
    return folder.group(1) if folder else ''


def _stated(mesh):
    """What the MT code and the project folders say, or None."""
    properties = mesh.get('properties') or {}
    named = str(properties.get('Process') or '').strip()
    if named:
        for process, words in WORDS:
            if re.search(words, named, re.I):
                return Recognised(process, STATED, f'its Process property says {named}', said=named)
        return Recognised('other', STATED, f'its Process property says {named}, which has no steps of its own yet', said=named)
    folder = in_bought_folder(mesh.get('part_file'))
    if folder:
        return Recognised('bought', STATED, f'it is in the project\'s Parts/{folder} folder')
    if isinstance(mesh.get('sheet'), dict):
        return Recognised('sheet', STATED, 'drawn with Sheet Metal')
    if properties.get('Plate') or str(properties.get('Stock') or '').startswith('PL '):      # a gusset or plate of a weldment has a Cut length too
        return Recognised('sheet', STATED, 'drawn as a plate')
    if 'Stock' in properties and 'Cut length' in properties:
        return Recognised('frame', STATED, 'a member with a stock and a cut length')
    if properties.get('Wire'):
        return Recognised('bought', STATED, 'a wire or cable')
    number = str(properties.get('Part number') or '')
    if 'Stock' not in properties and (properties.get('Standard') or re.match(r'(?:ISO|DIN|EN|ASME)\b', number)):
        return Recognised('bought', STATED, f'a standard part ({properties.get("Standard") or number})')
    return None


def recognise(mesh, shop=None, made=1, category=''):
    """How the part is made (Recognised): `made` is how many of it, `category` its material's in the materials library."""
    shop = shop or {}
    stated = _stated(mesh)
    properties = mesh.get('properties') or {}
    if stated:
        plain = stated.process in ('sheet', 'frame', 'board') and not isinstance(mesh.get('sheet'), dict) and ('Cut length' not in properties or stated.process == 'sheet')
        form = _form(mesh) if plain else None
        return stated._replace(form=form or (_bent_form(mesh) if stated.process == 'sheet' else None)) if plain else stated
    name, category = str(mesh.get('material') or ''), str(category or '').lower()
    material = name.lower()
    if not material:
        return Recognised('unclear', CHOOSE, 'it has no material: give it one, or choose a process', _form(mesh))
    wood = bool(WOOD.search(material)) and category not in ('composite', 'polymer')
    if not wood and category != 'metal' and (category == 'polymer' or not category and any(word in material for word in POLYMERS)):
        many = made >= float(shop.get('mould_from_quantity') or 1000)
        return Recognised('moulded' if many else 'printed', GUESSED, f'plastic, {made:g} made')
    metal = not wood and (category == 'metal' or not category and any(word in material for word in METALS))
    if not wood and not metal:
        return Recognised('unclear', CHOOSE, f'{name} has no usual process here', _form(mesh))
    form = _form(mesh)
    if form and form['kind'] == 'bar':
        return Recognised('frame', GUESSED, f'{"wood" if wood else "metal"}, the same section along its length', form)
    if form and wood:
        return Recognised('board', GUESSED, 'wood, flat with one thickness', form)
    if form and form['thickness'] <= float(shop.get('sheet_max_mm') or 25):
        return Recognised('sheet', GUESSED, 'metal, flat with one thickness', form)
    if wood:
        return Recognised('unclear', CHOOSE, 'wood, but neither flat nor one section along its length')
    if form:
        return Recognised('machined', GUESSED, f'metal, {form["thickness"]:.4g} mm thick: more than the shop cuts from sheet', form)
    bent = _bent_form(mesh)
    if bent and bent['thickness'] <= float(shop.get('sheet_max_mm') or 25):
        return Recognised('sheet', GUESSED, f"metal, {bent['why']}", bent)
    fill = _fill(mesh)
    if fill is not None and fill < LEAST_FILL:
        return Recognised('unclear', CHOOSE, f'metal that fills only {fill * 100:.0f}% of its box: bent, cast, welded or milled?')
    return Recognised('machined', GUESSED, 'metal, neither flat nor a plain bar')


def _fill(mesh):
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.ops.make import oriented_box
    try:
        half = oriented_box(shape_of(mesh))[2]
        return float(mesh['volume']) / (8 * half[0] * half[1] * half[2])
    except (ValueError, KeyError, TypeError, ZeroDivisionError, RuntimeError):
        return None


def stock_words(mesh, found, stock=()):
    """What the part is cut from, in words. `stock` is its blank or box in mm (geometry_cost.stock_mm)."""
    properties, form = mesh.get('properties') or {}, found.form
    if found.process in ('bought', 'printed', 'moulded', 'other', 'unclear'):
        return ''
    if found.process == 'frame' and properties.get('Cut length'):
        return f"{properties['Stock']}, {properties['Cut length']}"
    if form and form['kind'] == 'bar' and found.process == 'frame':
        section = f"Ø{round(form['width'], 1):g}" if form['round'] else f"{round(form['width'], 1):g} x {round(form['thickness'], 1):g}"
        return f"{section} mm {'bar' if form['solid'] else 'tube or profile'}, {round(form['length'], 1):g} mm"
    if form and form['kind'] == 'flat' and found.process in ('sheet', 'board'):
        return f"{round(form['thickness'], 1):g} mm {found.process}, {round(form['length'], 1):g} x {round(form['width'], 1):g} mm"
    if form and form['kind'] == 'bent':
        return f"{round(form['thickness'], 2):g} mm sheet, {form['bends']} bend{'' if form['bends'] == 1 else 's'}"
    if len(stock) == 3:
        if found.process == 'sheet':
            thick = float((mesh.get('sheet') or {}).get('thickness') or 0) * 1000 or stock[2]
            return f'{round(thick, 1):g} mm sheet, {round(stock[0], 1):g} x {round(stock[1], 1):g} mm'
        return f'{round(stock[0], 1):g} x {round(stock[1], 1):g} x {round(stock[2], 1):g} mm'
    if found.process == 'sheet' and (mesh.get('sheet') or {}).get('thickness'):      # no flat pattern to measure: the thickness is still known
        return f"{round(float(mesh['sheet']['thickness']) * 1000, 1):g} mm sheet"
    return ''
