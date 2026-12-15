"""Interference between the solids of a model: which pairs share volume, and which of those overlaps are expected.

Used by tools/audit_interference.py (the whole model in one pose) and by Simulation > Motion's clash check (mtstudio/motion/clashes.py:
the moving parts at poses across each joint's range). A pair is a clash when the exact boolean intersection of the two solids holds more
than `MIN_MM3`; touching faces and tangent contacts have no volume. Some overlaps are expected and are labelled, not reported as faults:

- `thread`: a screw's thread in its tapped hole (the overlap stays between 80 % of the shank's radius, where a tap drill leaves metal, and
  the shank itself; a head sunk into a part or a shank running into solid metal is a fault),
- `chain`: chain links on sprocket teeth (the links are not phased to the teeth, RoadBike drivetrain finding D10),
- `one part`: two bodies of one placed part (a bottle and its cap, a guard and its stays).
"""
from __future__ import annotations

import re

MIN_MM3 = 0.5


def volume(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    return props.Mass()


def body_info(mesh):
    """What the checks need to know of one built body: its output group and index, box, part (the step that placed it), whether it is a
    screw or a cable, and a name to show."""
    group = re.match(r'geometry_mt_outputs\.(\w+)\[(\d+)\]', mesh['id'])
    geometry = mesh.get('geometry_id') or ''
    props = mesh.get('properties') or {}
    name = props.get('Name') or props.get('Wire') or mesh.get('label') or mesh['id'].split('.')[-1]
    return {'id': mesh['id'], 'group': group[1] if group else str(mesh.get('output_port') or mesh['id'].split('.')[-1]).split('[')[0],
            'n': int(group[2]) if group else 0, 'bounds': mesh['bounds'], 'material': mesh.get('material'),
            'what': f"{mesh.get('representation', '?')} r={mesh.get('radius') or 0:.4f}",
            'screw': mesh.get('representation') == 'fastener' or 'screw' in str(props.get('Name', '')).lower(),
            'cable': mesh.get('representation') == 'spline_cable' or props.get('Run') == 'cable',
            'part': geometry.split('.')[1] if geometry.count('.') > 1 else '', 'name': str(name)}


def boxes_meet(a, b):
    return all(a[k] <= b[k + 3] and b[k] <= a[k + 3] for k in range(3))


def overlapping_pairs(info, keep=None):
    """Pairs of body ids whose boxes overlap, swept along x; `keep(a, b)` can leave pairs out."""
    order = sorted(info, key=lambda i: info[i]['bounds'][0])
    pairs = []
    for position, a in enumerate(order):
        limit = info[a]['bounds'][3]
        for b in order[position + 1:]:
            if info[b]['bounds'][0] > limit:
                break
            if boxes_meet(info[a]['bounds'], info[b]['bounds']) and (keep is None or keep(a, b)):
                pairs.append((a, b))
    return pairs


def _shank(shape):
    """The screw's shank: the axis and radius of its biggest cylindrical face."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    best = None
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Cylinder:
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            if best is None or props.Mass() > best[0]:
                best = (props.Mass(), surface.Cylinder())
        explorer.Next()
    return best and best[1]


def expected(info, shapes, a, b, common):
    """Why the overlap `common` of bodies a and b is not a fault ('thread', 'chain', 'one part'), or '' when it is one."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    groups = (info[a]['group'], info[b]['group'])
    if 'chain' in groups:
        return 'chain'
    for screw in (a, b):
        if info[screw]['screw']:
            cylinder = _shank(shapes[screw])
            if cylinder is None:
                continue
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
            from OCP.gp import gp_Ax2, gp_Pnt
            axis = cylinder.Axis()
            o, d = axis.Location(), axis.Direction()
            start = gp_Pnt(o.X() - d.X(), o.Y() - d.Y(), o.Z() - d.Z())        # 2 m along the axis covers any screw
            core = BRepPrimAPI_MakeCylinder(gp_Ax2(start, d), cylinder.Radius() * 0.8, 2.0).Shape()
            inner = BRepAlgoAPI_Common(common, core)
            shank = BRepAlgoAPI_Common(common, BRepPrimAPI_MakeCylinder(gp_Ax2(start, d), cylinder.Radius() * 1.02, 2.0).Shape())
            outside = volume(common) - volume(shank.Shape()) if shank.IsDone() else 1.0   # a head sunk into the part is not a thread
            if inner.IsDone() and volume(inner.Shape()) * 1e9 < 0.5 and outside * 1e9 < 0.5:
                return 'thread'
    if groups[0] == groups[1] and info[a]['part'] == info[b]['part'] and info[a]['part']:
        return 'one part'
    return ''


WHY = {'thread': 'A screw in its threaded hole', 'chain': 'A chain on its teeth'}


def meant(a, b, common):
    """Why two parts of the Interference check, each (mesh, shape), are meant to overlap (a WHY text), or ''. The same rules as the motion check, and a
    chain only as far as a tooth reaches into a link: a chain drawn through a frame tube is a fault."""
    try:
        info = {}
        for key, (mesh, _) in (('a', a), ('b', b)):
            info[key] = body_info({'id': key, **mesh})
            info[key]['part'] = ''      # bodies of one part are left out before this
        why = expected(info, {'a': a[1], 'b': b[1]}, 'a', 'b', common)
        if why == 'chain':
            link = a if info['a']['group'] == 'chain' else b
            why = why if volume(common) < volume(link[1]) / 3 else ''
        return WHY.get(why, '')
    except Exception:       # noqa: BLE001 - not known to be meant: shown as an overlap
        return ''


def clash(info, shapes, a, b, minimum=MIN_MM3):
    """{ 'volume' (mm3), 'expected' (why, or ''), 'at' (the overlap's centre, mm) } when bodies a and b share more than `minimum` mm3,
    else None. `shapes` maps body ids to exact shapes."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    try:
        common = BRepAlgoAPI_Common(shapes[a], shapes[b])
        if not common.IsDone():
            return None
        v = volume(common.Shape()) * 1e9
        if v <= minimum:
            return None
        box = Bnd_Box()
        BRepBndLib.Add_s(common.Shape(), box)
        lo, hi = box.CornerMin(), box.CornerMax()
        at = [round((p + q) * 500, 1) for p, q in ((lo.X(), hi.X()), (lo.Y(), hi.Y()), (lo.Z(), hi.Z()))]
        return {'volume': v, 'expected': expected(info, shapes, a, b, common.Shape()), 'at': at}
    except Exception:
        return None
