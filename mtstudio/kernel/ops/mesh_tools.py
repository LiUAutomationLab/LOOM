"""Mesh tools (MeshFromSolid, MeshCombine, MeshReduce, MeshSmooth, MeshRemesh, MeshPlaneCut); geometry in mtstudio.kernel.geometry_mesh_tools."""
from __future__ import annotations


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_mesh_tools
        return getattr(geometry_mesh_tools, name)(raw)
    return run


def _r(*names):
    return {name: 'inputs.' + name for name in names}


S, STR, L, A, R, I = 'Surface', 'String', 'Length', 'Angle', 'Real', 'Integer'
KERNEL_OPS = {
    'meshFromSolid': ({'solid': 'Solid', 'size': L, 'angle': A}, {'surface': S}, _r('solid', 'size', 'angle'), _call('op_mesh_from_solid'),
                      'A solid as a mesh of triangles, at most size off the true surface'),
    'meshCombine': ({'target': S, 'tool': S, 'tools': 'List<Surface>', 'how': STR}, {'surface': S}, _r('target', 'tool', 'tools', 'how'),
                    _call('op_mesh_combine'), 'Closed meshes joined, cut or intersected (manifold3d)'),
    'meshReduce': ({'mesh': S, 'tolerance': L}, {'surface': S}, _r('mesh', 'tolerance'), _call('op_mesh_reduce'),
                   'A closed mesh with fewer triangles, staying within tolerance of the original'),
    'meshSmooth': ({'mesh': S, 'passes': I, 'strength': R}, {'surface': S}, _r('mesh', 'passes', 'strength'), _call('op_mesh_smooth'),
                   'A mesh smoothed (Taubin: noise removed without shrinking it); open edges stay put'),
    'meshRemesh': ({'mesh': S, 'length': L}, {'surface': S}, _r('mesh', 'length'), _call('op_mesh_remesh'),
                   'A closed mesh with its triangles split until no edge is longer than length'),
    'meshPlaneCut': ({'mesh': S, 'plane': 'Plane', 'keep': STR}, {'surface': S}, _r('mesh', 'plane', 'keep'), _call('op_mesh_plane_cut'),
                     'A closed mesh cut by a plane, the side kept capped so it stays closed'),
}
