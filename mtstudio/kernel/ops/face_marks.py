"""Surface finish, datum letters and geometric tolerance frames on the faces of a part (audit DM-142, DM-143, DM-144; geometry_face_marks.py)."""


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_face_marks
        return getattr(geometry_face_marks, name)(raw)
    return run


def _row(inputs, name, words):
    inputs = {'solid': 'Solid', 'at': 'List<Point>', **inputs}
    return inputs, {'solid': 'Solid'}, {key: 'inputs.' + key for key in inputs}, _call(name), words


KERNEL_OPS = {
    'surfaceFinish': _row({'roughness': 'String', 'process': 'String', 'removal': 'String'}, 'op_surface_finish', 'A surface finish asked for on faces of a part; the shape stays as it was'),
    'datumFeature': _row({'letter': 'String'}, 'op_datum_feature', 'A datum letter on a face of a part; the shape stays as it was'),
    'geometricTolerance': _row({'characteristic': 'String', 'tolerance': 'Length', 'zone': 'String', 'material': 'String', 'datums': 'List<String>'}, 'op_geometric_tolerance',
                               'A geometric tolerance (flatness, position, ...) on faces of a part; the shape stays as it was'),
}
