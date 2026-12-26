"""Work package P2, exchange: meshes (STL, OBJ, glTF) and point clouds inserted from the model library, Convert Mesh, IGES / BREP / STEP shapes
as solids or surfaces, faces divided and geometry restricted for other programs."""


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


def _call(module, function, *extra):
    def run(raw):
        return getattr(__import__(f'mtstudio.kernel.{module}', fromlist=['x']), function)(raw, *extra)
    return run


M, F, X = 'geometry_mesh_import', 'geometry_point_fit', 'geometry_exchange_tools'

KERNEL_OPS = {
    'insertMesh': ({'path': 'String', 'unit': 'String', 'upAxis': 'String', 'origin': 'String'}, {'surface': 'Surface'}, _routing('path', 'unit', 'upAxis', 'origin'),
                   _call(M, 'op_insert_mesh'),
                   'Reads a mesh (STL, OBJ, glTF / GLB) from the model library and shows its triangles as a surface'),
    'convertMesh': ({'mesh': 'Surface', 'merge': 'Boolean', 'angle': 'Angle', 'tolerance': 'Length', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('mesh', 'merge', 'angle', 'tolerance', 'bodies'), _call(M, 'op_convert_mesh'),
                    'A watertight mesh as a solid: one face per triangle sewn closed, triangles in one plane merged into one face'),
    'insertPointCloud': ({'path': 'String', 'unit': 'String', 'tolerance': 'Length', 'maxPoints': 'Integer', 'filter': 'String', 'origin': 'String',
                          'pointSize': 'Real', 'colourBy': 'String', 'pointColour': 'String', 'highColour': 'String', 'heightMin': 'Length', 'heightMax': 'Length'},
                         {'surface': 'Surface', 'count': 'Integer'}, _routing('path', 'unit', 'tolerance', 'maxPoints', 'filter', 'origin',
                             'pointSize', 'colourBy', 'pointColour', 'highColour', 'heightMin', 'heightMax'),
                         _call(F, 'op_insert_point_cloud'), 'Reads a point cloud (x y z per line) from the model library and fits a smooth surface through it'),
    'importIges': ({'path': 'String', 'unit': 'String', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('path', 'unit', 'bodies'),
                   _call(M, 'op_import_shape', ('iges',)), 'Reads an IGES file from the model library as a solid (a surface model is sewn closed)'),
    'importBrep': ({'path': 'String', 'unit': 'String', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('path', 'unit', 'bodies'),
                   _call(M, 'op_import_shape', ('brep',)), 'Reads an Open CASCADE BREP file from the model library as a solid'),
    'importDocument': ({'path': 'String', 'unit': 'String', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('path', 'unit', 'bodies'),
                       _call(M, 'op_import_shape', ('xbf',)), 'Reads the parts of a LOOM native document (.xbf, Open CASCADE XCAF) from the model library'),
    'importSurfaceFile': ({'path': 'String', 'unit': 'String'}, {'surface': 'Surface'}, _routing('path', 'unit'), _call(M, 'op_import_surface'),
                          'Reads the faces of an IGES, BREP or STEP file from the model library as a surface (for surface models that do not close)'),
    'divideFaces': ({'solid': 'Solid', 'mode': 'String', 'splits': 'Integer'}, {'solid': 'Solid'}, _routing('solid', 'mode', 'splits'), _call(X, 'op_divide_faces'),
                    'ShapeUpgrade: closed faces split along their seams and B-spline faces split at kinks, for older CAD programs and meshers'),
    'restrictGeometry': ({'solid': 'Solid', 'mode': 'String', 'maxDegree': 'Integer', 'maxSegments': 'Integer'}, {'solid': 'Solid'},
                         _routing('solid', 'mode', 'maxDegree', 'maxSegments'), _call(X, 'op_restrict_geometry'),
                         'ShapeCustom: geometry converted to B-splines, limited in degree and spans, or turned into revolutions for an exchange partner'),
}

BUILDERS = {
    'p2_mesh_solid': lambda s: __import__('mtstudio.kernel.geometry_mesh_import', fromlist=['x']).make_mesh_solid(s),
    'p2_import': lambda s: __import__('mtstudio.kernel.geometry_mesh_import', fromlist=['x']).make_import(s),
    'p2_divide': lambda s: __import__('mtstudio.kernel.geometry_exchange_tools', fromlist=['x']).make_divide(s),
    'p2_restrict': lambda s: __import__('mtstudio.kernel.geometry_exchange_tools', fromlist=['x']).make_restrict(s),
}
