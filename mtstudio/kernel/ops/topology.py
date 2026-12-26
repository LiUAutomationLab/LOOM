"""Topology optimisation (Geometry.Operations.TopologyOptimise); the method is in mtstudio.kernel.geometry_topopt."""
from __future__ import annotations

import math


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
            'smooth': int(round(_num(raw.get('smooth') if raw.get('smooth') is not None else 3, 'smooth', nonnegative=True)))}
    return _carry(native_solid(spec), raw['solid'])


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
    i0 = np.maximum(np.floor((lo - origin) / h).astype(int), 0)
    i1 = np.minimum(np.ceil((hi - origin) / h).astype(int), np.asarray(shape_counts))
    nodes = []
    nnx, nny = shape_counts[0] + 1, shape_counts[1] + 1
    for i in range(i0[0], i1[0] + 1):
        for j in range(i0[1], i1[1] + 1):
            for k in range(i0[2], i1[2] + 1):
                p = origin + h * np.array([i, j, k])
                gap = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), face)
                if gap.IsDone() and gap.Value() <= h * 0.5 + 1e-12:
                    nodes.append(i + nnx * (j + nny * k))
    if not nodes:
        raise ValueError('A support or load face is smaller than the grid: give more cells')
    return nodes


def make_topology(s):
    import numpy as np
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.Bnd import Bnd_Box
    from OCP.TopAbs import TopAbs_FACE, TopAbs_IN
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.geometry_mesh_import import mesh_shell
    from mtstudio.kernel.geometry_surface_edit import stitched_solid
    from mtstudio.kernel.geometry_topopt import MAX_CELLS, kept_mesh, optimise, optimise_with_stress
    from mtstudio.kernel.occ_compat import occ_face
    shape = build_shape(s['solid'])
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo = np.array([box.CornerMin().X(), box.CornerMin().Y(), box.CornerMin().Z()])
    hi = np.array([box.CornerMax().X(), box.CornerMax().Y(), box.CornerMax().Z()])
    h = float((hi - lo).max()) / s['cells']
    counts = np.maximum(np.round((hi - lo) / h).astype(int), 1)          # rounded, so a thin side is not padded with a row of cells outside it
    if counts.prod() > MAX_CELLS:
        raise ValueError(f'Topology optimisation: {counts.prod()} cells is more than {MAX_CELLS}; give fewer cells along the longest side')
    classifier = BRepClass3d_SolidClassifier(shape)
    active = np.zeros(tuple(counts), bool)
    for i in range(counts[0]):
        for j in range(counts[1]):
            for k in range(counts[2]):
                classifier.Perform(gp_Pnt(*(lo + h * (np.array([i, j, k]) + 0.5))), 1e-9)
                active[i, j, k] = classifier.State() == TopAbs_IN
    faces = []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        faces.append(occ_face(explorer.Current()))
        explorer.Next()
    fixed = sorted({n for pick in s['fixed'] for n in _face_nodes(shape, faces, pick, lo, h, counts)})
    cases = []
    for picks, force in ((s['loads'], s['force']), (s.get('loads2') or [], s.get('force2'))):
        if not picks:
            continue
        loads = {}
        for pick in picks:
            nodes = _face_nodes(shape, faces, pick, lo, h, counts)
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
    vertices, triangles = kept_mesh(densities, lo, h, smooth_passes=s['smooth'])
    solid = stitched_solid([mesh_shell(vertices.tolist(), triangles.tolist())], h * 1e-4)
    return _single_solid(solid, 'Topology optimisation')


KERNEL_OPS = {
    'topologyOptimise': ({'solid': 'Solid', 'fixedAt': 'List<Point>', 'loadsAt': 'List<Point>', 'fx': 'Real', 'fy': 'Real', 'fz': 'Real',
                          'fraction': 'Real', 'cells': 'Integer', 'iterations': 'Integer', 'smooth': 'Integer', 'loads2At': 'List<Point>',
                          'f2x': 'Real', 'f2y': 'Real', 'f2z': 'Real', 'symmetry': 'String', 'drawDirection': 'String', 'minMember': 'Length', 'stressLimit': 'Real'}, {'solid': 'Solid'},
                         {k: 'inputs.' + k for k in ('solid', 'fixedAt', 'loadsAt', 'fx', 'fy', 'fz', 'fraction', 'cells', 'iterations', 'smooth', 'loads2At',
                                                     'f2x', 'f2y', 'f2z', 'symmetry', 'drawDirection', 'minMember', 'stressLimit')}, op_topology,
                         'The stiffest shape within a design space that keeps a share of it, under loads on faces and supports on faces'),
}

BUILDERS = {'p37_topology': make_topology}
