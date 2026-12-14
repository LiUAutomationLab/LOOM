"""Tab and slot (docs/feature-gaps/CAD_TOOL_SWEEP.md, checked by hand), as the sheet-metal tab and slot of other CAD programs: two parts that
meet (the end face of one resting on the face of the other) get tabs on the first that pass through matching slots in the second, so they
locate each other for welding or for a slotted assembly.

The joint is the planar face of `tabPart` that lies on `slotPart`. `count` tabs `width` wide are spaced evenly along its long side, as thick
as that face is narrow and as long as `slotPart` is thick there (or `length`); the slots are the tabs grown by `clearance`. Works for any two
solid parts that meet that way, not only sheet metal.
"""
from __future__ import annotations

import math


def _joint_face(tab, slot):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    best = None
    explorer = TopExp_Explorer(tab, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane:
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            centre = props.CentreOfMass()
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
            gap = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(centre).Vertex(), slot)
            if gap.IsDone() and gap.Value() < 1e-6:
                direction = surface.Plane().Axis().Direction()
                normal = [direction.X(), direction.Y(), direction.Z()]
                if face.Orientation() == TopAbs_REVERSED:
                    normal = [-c for c in normal]
                if best is None or props.Mass() > best[3]:
                    best = (face, [centre.X(), centre.Y(), centre.Z()], normal, props.Mass())
        explorer.Next()
    if best is None:
        raise ValueError('Tab and slot: no flat face of the tab part rests on the slot part (they must touch face to face)')
    return best


def op_tab_and_slot(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
    count = int(round(_num(raw.get('count') or 2, 'count', positive=True)))
    spec = {'op': 'p36_tab_slot', 'tab': spec_of(raw['tabPart']), 'slot': spec_of(raw['slotPart']), 'count': count,
            'width': _num(raw.get('width') or 0.01, 'width', positive=True), 'length': _num(raw.get('length') or 0.0, 'length', nonnegative=True),
            'clearance': _num(raw.get('clearance') or 0.0002, 'clearance', nonnegative=True)}
    return {'tabPart': native_solid({**spec, 'side': 'tab'}), 'slotPart': native_solid({**spec, 'side': 'slot'})}


def make_tab_slot(s):
    import numpy as np
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Ax2, gp_Dir, gp_Lin, gp_Pnt
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import occ_edge
    tab, slot = build_shape(s['tab']), build_shape(s['slot'])
    face, centre, normal, _ = _joint_face(tab, slot)
    n = np.asarray(normal, float)
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    inside = BRepClass3d_SolidClassifier(tab, gp_Pnt(*(np.asarray(centre) + n * 1e-5)), 1e-7)
    if inside.State() == TopAbs_IN:          # the face's own orientation is not to be trusted: n must point out of the tab part, into the slot part
        n = -n
    # the joint face's long side: its longest straight edge
    longest, along = 0.0, None
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
        vec = np.array([b.X() - a.X(), b.Y() - a.Y(), b.Z() - a.Z()])
        if np.linalg.norm(vec) > longest:
            longest, along = float(np.linalg.norm(vec)), vec / np.linalg.norm(vec)
        explorer.Next()
    across = np.cross(n, along)
    # the face's narrow size across it (the tab thickness), from its edges' extent across
    extents = []
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        for u in (curve.FirstParameter(), curve.LastParameter()):
            p = curve.Value(u)
            extents.append(np.dot(np.array([p.X(), p.Y(), p.Z()]) - np.asarray(centre), across))
        explorer.Next()
    thickness = max(extents) - min(extents)
    length = s['length']
    if length <= 0:
        ray = IntCurvesFace_ShapeIntersector()
        ray.Load(slot, 1e-7)
        ray.Perform(gp_Lin(gp_Pnt(*centre), gp_Dir(*n)), 0.0, 1e6)
        # the joint face lies on the slot part's face, so the ray's first hit is that face itself: the thickness is the next one through it
        depths = sorted(ray.WParameter(i) for i in range(1, ray.NbPnt() + 1) if ray.WParameter(i) > 1e-5)
        if not depths:
            raise ValueError('Tab and slot: the slot part is not behind the joint face')
        length = depths[0]
    width = s['width']
    if s['count'] * width >= longest:
        raise ValueError('Tab and slot: the tabs do not fit along the joint; fewer or narrower tabs')

    def box(grow):
        boxes = []
        for k in range(s['count']):
            offset = (k + 0.5) / s['count'] * longest - longest / 2
            corner = np.asarray(centre) + along * (offset - width / 2 - grow) - across * (thickness / 2 + grow) - n * grow
            frame = gp_Ax2(gp_Pnt(*corner), gp_Dir(*n), gp_Dir(*along))
            boxes.append(BRepPrimAPI_MakeBox(frame, width + 2 * grow, thickness + 2 * grow, length + 2 * grow).Shape())
        return boxes

    result = tab if s['side'] == 'tab' else slot
    for tool in box(0.0 if s['side'] == 'tab' else s['clearance']):
        op = tune(BRepAlgoAPI_Fuse(result, tool) if s['side'] == 'tab' else BRepAlgoAPI_Cut(result, tool))
        op.Build()
        if not op.IsDone():
            raise ValueError('Tab and slot: a tab or slot could not be made')
        result = op.Shape()
    return _single_solid(result, 'Tab and slot')


KERNEL_OPS = {
    'tabAndSlot': ({'tabPart': 'Solid', 'slotPart': 'Solid', 'count': 'Integer', 'width': 'Length', 'length': 'Length', 'clearance': 'Length'},
                   {'tabPart': 'Solid', 'slotPart': 'Solid'}, {k: 'inputs.' + k for k in ('tabPart', 'slotPart', 'count', 'width', 'length', 'clearance')},
                   op_tab_and_slot, 'Tabs on one part through matching slots in the part it rests on'),
}

BUILDERS = {'p36_tab_slot': make_tab_slot}
