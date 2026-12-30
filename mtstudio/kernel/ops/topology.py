"""Topology optimisation (Geometry.Operations.TopologyOptimise); the method is in mtstudio.kernel.geometry_topopt."""
from __future__ import annotations

import math
import time


def op_topology(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    fixed = [list(_point(p, 'fixedAt')) for p in raw.get('fixedAt') or []]
    loads = [list(_point(p, 'loadsAt')) for p in raw.get('loadsAt') or []]
    if not fixed:
        raise ValueError('Topology optimisation needs at least one support: a point on each face that is held (fixedAt)')
    if not loads:
        raise ValueError('Topology optimisation needs at least one load: a point on each face that is pushed or pulled (loadsAt)')
    force = [_num(raw.get(k, d), k) for k, d in (('fx', 0.0), ('fy', 0.0), ('fz', -1.0))]
    if not any(force):
        raise ValueError('The load needs a direction: fx, fy and fz are all 0')
    fraction = _num(raw.get('fraction') or 0.3, 'fraction', positive=True)
    if fraction >= 1:
        raise ValueError('fraction is the share of the design space to keep, below 1 (0.3 keeps 30 %)')
    second = [list(_point(p, 'loads2At')) for p in raw.get('loads2At') or []]
    force2 = [_num(raw.get(k, 0.0), k) for k in ('f2x', 'f2y', 'f2z')]
    if second and not any(force2):
        raise ValueError('The second load case needs a direction: f2x, f2y and f2z are all 0')
    symmetry = ''.join(sorted(set(str(raw.get('symmetry') or '').lower().replace('none', '').replace(' ', ''))))
    if any(axis not in 'xyz' for axis in symmetry):
        raise ValueError('symmetry names the axes whose middle plane the shape is mirrored across: x, y, z, xy, xz, yz, xyz or none')
    draw = str(raw.get('drawDirection') or '').strip().lower().replace('none', '')
    if draw and draw not in {'+x', '-x', '+y', '-y', '+z', '-z'}:
        raise ValueError('drawDirection is the way a mould tool comes off: +x, -x, +y, -y, +z, -z or none')
    member = _num(raw.get('minMember') or 0.0, 'minMember', nonnegative=True)
    stress = _num(raw.get('stressLimit') or 0.0, 'stressLimit', nonnegative=True)   # MPa; 0: no limit (OPT-048)
    spec = {'op': 'p37_topology', 'solid': spec_of(raw['solid']), 'fixed': fixed, 'loads': loads, 'force': force, 'fraction': fraction,
            'loads2': second, 'force2': force2, 'symmetry': symmetry, 'draw': draw, 'member': member, 'stress': stress,
            'cells': int(round(_num(raw.get('cells') or 30, 'cells', positive=True))),
            'iterations': int(round(_num(raw.get('iterations') or 40, 'iterations', positive=True))),
            'made': 6,      # how the kept cells become a solid: a new number leaves what an older way made in the cache behind
            'smooth': int(round(_num(raw.get('smooth') if raw.get('smooth') is not None else 3, 'smooth', nonnegative=True)))}
    result = _carry(native_solid(spec), raw['solid'])
    if result.get('topology_note'):
        result['warnings'] = [*(result.get('warnings') or []), result['topology_note']]
    return result


NOTES = {}      # what was left out or added while a shape was made, by its build spec: read right after the build (geometry_kernel._loose_fact)


def note_of(spec) -> str:
    return NOTES.get(repr(sorted((key, str(value)) for key, value in spec.items())), '')


def _said(info, cell) -> str:
    out = []
    if info['loose_pieces']:
        out.append(f"{info['loose_pieces']} loose piece{'s' if info['loose_pieces'] > 1 else ''} that carried no load left out ({info['loose_cells'] * cell * 1e9:.3g} mm³)")
    if info['added_cells']:
        out.append(f"{info['added_cells']} cell{'s' if info['added_cells'] > 1 else ''} added where the shape touched itself only along an edge or at a corner, and the skin drawn in so the volume is unchanged")
    if info['removed_cells']:
        out.append(f"{info['removed_cells']} cell{'s' if info['removed_cells'] > 1 else ''} taken away at the rim of the design space, where only an edge or a corner held {'them' if info['removed_cells'] > 1 else 'it'} ({info['removed_cells'] * cell * 1e9:.3g} mm³)")
    return 'Topology optimisation: ' + '; '.join(out) + '.' if out else ''


def _flat_faces(faces, lo, hi, h, counts, picks):
    """The flat faces of the design space square to the grid, as kept_mesh takes them: the picked ones with their nodes, and those on the outside."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    out = []
    for face in faces:
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        plane = surface.Plane()
        normal, at = plane.Axis().Direction(), plane.Location()
        parts, place = [abs(normal.X()), abs(normal.Y()), abs(normal.Z())], [at.X(), at.Y(), at.Z()]
        axis = max(range(3), key=lambda k: parts[k])
        if parts[axis] < 1 - 1e-9:
            continue
        for end, level in ((lo[axis], 0), (hi[axis], int(counts[axis]))):
            if abs(place[axis] - end) < 1e-5:
                out.append((axis, level, place[axis], None))
        for picked, nodes in picks:
            if picked.IsSame(face):
                level = int(round((place[axis] - lo[axis]) / h[axis]))
                if 0 < level < counts[axis]:
                    out.append((axis, level, place[axis], nodes))
    return out


def _solid_of(vertices, triangles):
    """One solid from a closed mesh whose triangles share their corners, its flat parts made whole faces."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepLib import BRepLib
    from OCP.GProp import GProp_GProps
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Shell
    from mtstudio.kernel.geometry_kernel import _single_solid
    from mtstudio.kernel.geometry_mesh_import import mesh_shell
    from mtstudio.kernel.geometry_topopt import _volume
    shell, builder = TopoDS_Shell(), BRep_Builder()
    builder.MakeShell(shell)
    explorer = TopExp_Explorer(mesh_shell(vertices.tolist(), triangles.tolist()), TopAbs_FACE)
    while explorer.More():
        builder.Add(shell, explorer.Current())
        explorer.Next()
    if not BRep_Tool.IsClosed_s(shell):
        raise ValueError('Topology optimisation: the skin of the shape is not closed')
    shell.Closed(True)
    solid = BRepBuilderAPI_MakeSolid(shell).Solid()
    BRepLib.OrientClosedSolid_s(solid)
    merge = ShapeUpgrade_UnifySameDomain(solid, True, True, False)
    merge.SetAngularTolerance(1e-7)
    merge.Build()
    wanted = _volume(vertices, triangles)
    for made in (merge.Shape(), solid):      # merging the flat parts can lose a face with holes: then the shape keeps its triangles
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(made, props)
        if BRepCheck_Analyzer(made).IsValid() and abs(props.Mass() / wanted - 1) < 1e-4:
            return _single_solid(made, 'Topology optimisation')
    raise ValueError('Topology optimisation: the shape did not become a valid solid. Give more cells.')


def _face_nodes(shape, faces, pick, origin, h, shape_counts):
    """Grid nodes lying on the face of `shape` nearest `pick` (within half a cell of it)."""
    import numpy as np
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box
    from OCP.gp import gp_Pnt
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*pick)).Vertex()
    face = min(faces, key=lambda f: BRepExtrema_DistShapeShape(vertex, f).Value())
    box = Bnd_Box()
    BRepBndLib.Add_s(face, box)
    lo = np.array([box.CornerMin().X(), box.CornerMin().Y(), box.CornerMin().Z()]) - h
    hi = np.array([box.CornerMax().X(), box.CornerMax().Y(), box.CornerMax().Z()]) + h
    slack, h = float(np.max(h)), np.asarray(h, float)
    i0 = np.maximum(np.floor((lo - origin) / h).astype(int), 0)
    i1 = np.minimum(np.ceil((hi - origin) / h).astype(int), np.asarray(shape_counts))
    nodes = []
    nnx, nny = shape_counts[0] + 1, shape_counts[1] + 1
    for i in range(i0[0], i1[0] + 1):
        for j in range(i0[1], i1[1] + 1):
            for k in range(i0[2], i1[2] + 1):
                p = origin + h * np.array([i, j, k])
                gap = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), face)
                if gap.IsDone() and gap.Value() <= slack * 0.5 + 1e-12:
                    nodes.append(i + nnx * (j + nny * k))
    if not nodes:
        raise ValueError('A support or load face is smaller than the grid: give more cells')
    return face, nodes


def make_topology(s):
    import numpy as np
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.Bnd import Bnd_Box
    from OCP.TopAbs import TopAbs_FACE, TopAbs_IN
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_topopt import MAX_CELLS, FallsApart, crossings, kept_cells, kept_mesh, optimise, optimise_with_stress
    from mtstudio.kernel.occ_compat import occ_face
    shape = build_shape(s['solid'])
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo = np.array([box.CornerMin().X(), box.CornerMin().Y(), box.CornerMin().Z()])
    hi = np.array([box.CornerMax().X(), box.CornerMax().Y(), box.CornerMax().Z()])
    h = float((hi - lo).max()) / s['cells']
    counts = np.maximum(np.round((hi - lo) / h).astype(int), 1)          # rounded, so a thin side is not padded with a row of cells outside it
    cell = (hi - lo) / counts      # the grid fills the design space: its cells are as good as cubes, a little longer one way where the sides are no whole number of cells
    if counts.prod() > MAX_CELLS:
        raise ValueError(f'Topology optimisation: {counts.prod()} cells is more than {MAX_CELLS}; give fewer cells along the longest side')
    classifier = BRepClass3d_SolidClassifier(shape)
    active = np.zeros(tuple(counts), bool)
    for i in range(counts[0]):
        for j in range(counts[1]):
            for k in range(counts[2]):
                classifier.Perform(gp_Pnt(*(lo + cell * (np.array([i, j, k]) + 0.5))), 1e-9)
                active[i, j, k] = classifier.State() == TopAbs_IN
    faces = []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        faces.append(occ_face(explorer.Current()))
        explorer.Next()
    held = [_face_nodes(shape, faces, pick, lo, cell, counts) for pick in s['fixed']]
    fixed = sorted({n for _face, nodes in held for n in nodes})
    cases, loaded = [], []
    for picks, force in ((s['loads'], s['force']), (s.get('loads2') or [], s.get('force2'))):
        if not picks:
            continue
        loads = {}
        for pick in picks:
            face, nodes = _face_nodes(shape, faces, pick, lo, cell, counts)
            loaded.append((face, nodes))
            share = np.asarray(force) / len(nodes)
            for n in nodes:
                loads[n] = loads.get(n, np.zeros(3)) + share
        cases.append(loads)
    # the thinnest member is about the filter's diameter: a minimum member size sets the filter radius in cells (OPT-048)
    radius = max(1.5, s.get('member', 0.0) / h / 2) if s.get('member') else 1.5
    options = {'iterations': s['iterations'], 'radius': radius, 'symmetry': tuple('xyz'.index(a) for a in s.get('symmetry') or ''), 'draw': s.get('draw') or ''}
    if s.get('stress'):   # forces in N, the grid in metres: the stiffest layout that keeps the stress under the limit, keeping more if it must
        info = {}
        densities, _ = optimise_with_stress(active, fixed, cases, s['fraction'], s['stress'] * 1e6, h, info=info, **options)
        if not info['meets_limit']:
            worst = 'the loads are not carried to a support' if info['max_stress_pa'] == float('inf') else f"its highest stress is {info['max_stress_pa'] / 1e6:.0f} MPa"
            raise ValueError(f"Topology optimisation: even keeping 95 % of the design space, {worst}, over the limit of {s['stress']:g} MPa. "
                             'Raise the limit, lower the force, or give a larger design space')
    else:
        densities, _ = optimise(active, fixed, cases, s['fraction'], **options)
    info, picks = {}, [nodes for _face, nodes in loaded]
    try:
        kept = kept_cells(densities, active, fixed, picks, info=info)
    except FallsApart as why:
        works, end = None, time.monotonic() + 20      # a look for a share that works, not a second long run
        for share in (round(s['fraction'] + 0.05 * n, 2) for n in range(1, 7)):      # the nearest share that holds together, so the message can name it
            if share > 0.95 or time.monotonic() > end:
                break
            try:
                kept_cells(optimise(active, fixed, cases, share, **options)[0], active, fixed, picks)
                works = share
                break
            except FallsApart:
                continue
        raise ValueError(f"Topology optimisation: the shape falls apart when {s['fraction']:.0%} of the design space is kept: {why}. "
                         + (f'It holds together with fraction {works:g}.' if works else 'Keep more material (a larger fraction), or give more cells.')) from None
    vertices, triangles = kept_mesh(kept, lo, cell, _flat_faces(faces, lo, hi, cell, counts, held + loaded), smooth_passes=s['smooth'], cells=info['found_cells'] if s['smooth'] else None)
    if crossings(vertices, triangles):
        raise ValueError('Topology optimisation: the surface of the shape crosses itself, so it is no valid solid. Give more cells or fewer smoothing passes.')
    solid = _solid_of(vertices, triangles)
    if len(NOTES) > 200:
        NOTES.clear()
    NOTES[repr(sorted((key, str(value)) for key, value in s.items()))] = _said(info, float(cell.prod()))
    return solid


KERNEL_OPS = {
    'topologyOptimise': ({'solid': 'Solid', 'fixedAt': 'List<Point>', 'loadsAt': 'List<Point>', 'fx': 'Real', 'fy': 'Real', 'fz': 'Real',
                          'fraction': 'Real', 'cells': 'Integer', 'iterations': 'Integer', 'smooth': 'Integer', 'loads2At': 'List<Point>',
                          'f2x': 'Real', 'f2y': 'Real', 'f2z': 'Real', 'symmetry': 'String', 'drawDirection': 'String', 'minMember': 'Length', 'stressLimit': 'Real'}, {'solid': 'Solid'},
                         {k: 'inputs.' + k for k in ('solid', 'fixedAt', 'loadsAt', 'fx', 'fy', 'fz', 'fraction', 'cells', 'iterations', 'smooth', 'loads2At',
                                                     'f2x', 'f2y', 'f2z', 'symmetry', 'drawDirection', 'minMember', 'stressLimit')}, op_topology,
                         'The stiffest shape within a design space that keeps a share of it, under loads on faces and supports on faces'),
}

BUILDERS = {'p37_topology': make_topology}
