"""P14 Modify options: press pull on an edge, offset face without healing the neighbours, delete face leaving the gap open (a surface),
split face without the inner loops, boundary fill keeping its tools."""
import math

from mtstudio.kernel.geometry_model_options import TOLERANCE, _flag, _mul, _pts


# ---------------------------------------------------------------- press pull an edge into a face
EDGE_SHAPES = ('fillet', 'chamfer')


def press_pull_edges_wrap(impl):
    """Press pull with edgeAt: the picked edges pressed into a face, the corner taken off by the distance as a round (edgeShape fillet, the
    default) or a flat (chamfer). Faces named as before are pulled first."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import KERNEL, _num
        edges = _pts(raw, 'edgeAt')
        if not edges:
            return impl(raw)
        shape = str(raw.get('edgeShape') or 'fillet').strip().lower()
        if shape not in EDGE_SHAPES:
            raise ValueError(f"edgeShape must be one of: {', '.join(EDGE_SHAPES)}")
        distance = abs(_num(raw['distance'], 'distance'))
        if distance <= TOLERANCE:
            raise ValueError('Press pull needs a distance that is not zero')
        solid = impl(raw) if (str(raw.get('selector') or '').strip() or raw.get('at')) else raw['solid']
        at = [{'coordinates': p} for p in edges]
        if shape == 'fillet':
            return KERNEL['filletEdges'][3]({'solid': solid, 'radius': distance, 'selector': 'all', 'at': at})
        return KERNEL['chamferEdges'][3]({'solid': solid, 'distance': distance, 'selector': 'all', 'at': at})
    return run


# ---------------------------------------------------------------- offset face without healing
def offset_heal_wrap(impl):
    """Offset face with heal off: each picked flat face is thickened on its own by the distance (outward adds a slab, inward cuts one) and
    the neighbouring faces are left as they are, instead of being extended or trimmed to meet the moved face."""
    def run(raw):
        from mtstudio.kernel.geometry_face_edit import picked_spec
        from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid
        if raw.get('heal') is None or _flag(raw.get('heal')):
            return impl(raw)
        distance = _num(raw['distance'], 'distance')
        if abs(distance) <= TOLERANCE:
            raise ValueError('The offset distance must not be zero')
        return _carry(native_solid({'op': 'p14_offset_slab', **picked_spec(raw), 'distance': distance}), raw['solid'])
    return run


def _thickened_curved(face, distance):
    """The slab of a curved face moved by `distance` (outward positive), neighbours left alone: BRepOffset_MakeOffset in thickening mode gives the
    face's offset surface with walls along its normals as a solid (MakeThickSolidBySimple turns a curved slab out wrongly and its boolean with the part
    fails; this one joins cleanly, volumes checked on cylinders and fillets)."""
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Arc
    from mtstudio.kernel.geometry_face_edit import as_solid
    maker = BRepOffset_MakeOffset()
    maker.Initialize(face, distance, 1e-6, BRepOffset_Skin, False, False, GeomAbs_Arc, True, False)
    maker.MakeOffsetShape()
    if not maker.IsDone():
        raise ValueError('Open CASCADE could not thicken the curved face: leave heal on for it')
    return as_solid(maker.Shape(), 'Offset face')


def make_offset_slab(s):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from mtstudio.kernel.geometry_face_edit import faces_named
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    base = build_shape(s['solid'])
    shape = base
    from mtstudio.kernel.geometry_face_edit import as_solid
    from mtstudio.kernel.geometry_kernel import _unique_faces
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    from mtstudio.kernel.geometry_kernel import _face_normal
    for face in faces_named(base, s):
        if _face_normal(face) is None:
            slab = _thickened_curved(face, s['distance'])
            shape = _boolean_shape('union' if s['distance'] > 0 else 'difference', shape, slab)
            continue
        maker = BRepOffsetAPI_MakeThickSolid()
        maker.MakeThickSolidBySimple(face, s['distance'])
        maker.Build()
        if not maker.IsDone():
            raise ValueError('Open CASCADE could not thicken the face')
        # Open CASCADE hands the outward slab back turned inside out: its faces are sewn into a fresh, rightly turned solid
        sewing = new_sewing()
        for piece in _unique_faces(maker.Shape()):
            sewing.Add(piece)
        sewing.Perform()
        slab = as_solid(sewing.SewedShape(), 'Offset face')
        shape = _boolean_shape('union' if s['distance'] > 0 else 'difference', shape, slab)
    return _single_solid(shape, 'Offset face')


# ---------------------------------------------------------------- delete face, gap left open
def op_open_faces(raw):
    """Delete face with heal off: the picked faces taken away and nothing closes the gap, so what is left is an open skin (a surface body)
    rather than a solid: to patch with a surface of your own, or to thicken."""
    from mtstudio.kernel.geometry_kernel import _face_spec
    from mtstudio.kernel.geometry_surface_recipes import make
    spec = _face_spec(raw)
    return {'surface': make({'kind': 'p14_open_faces', **spec}, 'open skin')}


def open_faces_shape(recipe):
    from mtstudio.kernel.geometry_kernel import _select_faces, _unique_faces, build_shape
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    base = build_shape(recipe['solid'])
    gone = _select_faces(base, recipe.get('selector') or '', recipe.get('near') or (), recipe.get('facing'))
    if not gone:
        raise ValueError('No face to delete')
    sewing = new_sewing()
    kept = 0
    for face in _unique_faces(base):
        if not any(face.IsSame(other) for other in gone):
            sewing.Add(face)
            kept += 1
    if not kept:
        raise ValueError('Every face is deleted: nothing is left')
    sewing.Perform()
    return sewing.SewedShape()


def _offset_of_face(recipe):
    """The surface OffsetFaceSurface made, built again, so Thicken, Plies and the other Surface tools take the skin of a part (gap audit TR-144)."""
    from mtstudio.kernel.geometry_face_edit import simple_offset_face
    from mtstudio.kernel.geometry_kernel import build_shape
    return simple_offset_face(build_shape(recipe['solid']), recipe, recipe['distance'])


def _register():
    from mtstudio.kernel.geometry_surface_recipes import kind
    kind('p14_open_faces')(open_faces_shape)
    kind('offset face')(_offset_of_face)


_register()


# ---------------------------------------------------------------- split face: the outer outlines only
def split_loops_wrap(impl):
    """Split face with keepLoops off: only the outer outline of each sketch profile splits the face; its inner loops (holes) are left out.
    On (the default) every loop splits it, so a ring sketch leaves a ring of face."""
    def run(raw):
        from mtstudio.kernel.geometry_extrude_options import _loops_of
        from mtstudio.kernel.geometry_feature_options import _polygon_normal
        if raw.get('keepLoops') is None or _flag(raw.get('keepLoops')):
            return impl(raw)
        profiles = []
        for profile in raw.get('profiles') or []:
            if isinstance(profile, dict):
                loops, normal = _loops_of(profile, {'normal': profile.get('normal') or _polygon_normal(profile)})
                profiles.append({'loops': loops[:1], 'normal': list(normal), 'points': profile.get('points') or []})
        return impl({**raw, 'profiles': profiles})
    return run


# ---------------------------------------------------------------- boundary fill: keep the tools
def fill_tools_wrap(impl):
    """Boundary fill with keepTools: the tool bodies kept in the result beside the filled cells (one multi-body part); off (the default)
    the result is the cells alone, the tools left out."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
        made = impl(raw)
        if not _flag(raw.get('keepTools')):
            return made
        tools = [solid for solid in raw.get('solids') or [] if isinstance(solid, dict)]
        if not tools:
            return made
        return _carry(native_solid({'op': 'p1_bodies', 'parts': [spec_of(made), *(spec_of(tool) for tool in tools)], 'join': False}), made)
    return run
