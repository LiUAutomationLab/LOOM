"""Junction blend (Geometry.Operations.JunctionBlend): join bodies and round the seams where they meet, as the fillets at a tube junction, a
boss on a plate or a handle on a body (variable-size and face fillets in other CAD programs). For any solids.

The bodies are joined with one Open CASCADE fuse, whose section edges are exactly where the target and the tools meet; those edges are
filleted (BRepFilletAPI_MakeFillet). One radius rounds every seam; with points `at` and their `radii` the radius varies along the seams:
each seam vertex takes a radius weighted by distance from the picks (inverse square), and each edge runs linearly between its two vertex
radii, so the blend is continuous round a closed junction.
"""
from __future__ import annotations


def op_junction_blend(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    tools = list(raw.get('tools') or [])
    if isinstance(raw.get('tool'), dict):
        tools.insert(0, raw['tool'])
    if not tools:
        raise ValueError('Junction blend needs a tool body to join to the target (tool or tools)')
    radius = _num(raw['radius'], 'radius', positive=True)
    at = [list(_point(p, 'at')) for p in raw.get('at') or []]
    radii = [_num(v, 'radii', positive=True) for v in raw.get('radii') or []]
    if len(at) != len(radii):
        raise ValueError('Give one radius in radii for each point in at')
    spec = {'op': 'p28_junction', 'target': spec_of(raw['target']), 'tools': [spec_of(t) for t in tools], 'radius': radius, 'at': at, 'radii': radii}
    return _carry(native_solid(spec), raw['target'])


def _vertex_radius(point, at, radii, radius):
    if not at:
        return radius
    weights = []
    for pick, value in zip(at, radii):
        d2 = sum((a - b) ** 2 for a, b in zip(point, pick))
        if d2 < 1e-16:
            return value
        weights.append((1.0 / d2, value))
    total = sum(w for w, _ in weights)
    return sum(w * v for w, v in weights) / total


def make_junction(s):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.TopExp import TopExp
    from mtstudio.kernel.geometry_kernel import _single_solid, _sound_solid, build_shape
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import list_of_shape, occ_edge
    target = build_shape(s['target'])
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(target)
    for spec in s['tools']:
        tools.Append(build_shape(spec))
    fuse = tune(BRepAlgoAPI_Fuse())
    fuse.SetArguments(arguments)
    fuse.SetTools(tools)
    fuse.Build()
    if not fuse.IsDone() or fuse.Shape().IsNull():
        raise ValueError('Junction blend: the bodies could not be joined')
    joined = fuse.Shape()
    seams = [occ_edge(edge) for edge in fuse.SectionEdges()]
    if not seams:
        raise ValueError('Junction blend: the tool does not meet the target, so there is no seam to round')
    fillet = BRepFilletAPI_MakeFillet(joined)
    for edge in seams:
        if s['at']:
            ends = []
            for vertex in (TopExp.FirstVertex_s(edge), TopExp.LastVertex_s(edge)):
                p = BRep_Tool.Pnt_s(vertex)
                ends.append(_vertex_radius((p.X(), p.Y(), p.Z()), s['at'], s['radii'], s['radius']))
            fillet.Add(ends[0], ends[1], edge)
        else:
            fillet.Add(s['radius'], edge)
    try:
        fillet.Build()
    except Exception:
        pass
    if not fillet.IsDone() or fillet.Shape().IsNull() or not _sound_solid(fillet.Shape()):
        raise ValueError('Junction blend: the seams could not be rounded at this radius; try a smaller radius (it must fit the faces on both sides of the seam)'
                         + ('. A radius that varies round a seam with sharp corners (a square tube) often cannot be built: give one radius there' if s['at'] else ''))
    return _single_solid(fillet.Shape(), 'Junction blend')


KERNEL_OPS = {
    'junctionBlend': ({'target': 'Solid', 'tool': 'Solid', 'tools': 'List<Solid>', 'radius': 'Length', 'at': 'List<Point>', 'radii': 'List<Length>'},
                      {'solid': 'Solid'}, {key: 'inputs.' + key for key in ('target', 'tool', 'tools', 'radius', 'at', 'radii')}, op_junction_blend,
                      'Joins bodies and rounds the seams where they meet with one radius, or radii that vary along the seam from picked points'),
}

BUILDERS = {'p28_junction': make_junction}
