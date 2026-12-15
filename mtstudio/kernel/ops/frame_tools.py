"""Frames, welds and their parts (gap audit 2026-12-13, sheet All capabilities, TR rows): members that fit between other bodies and have their true section."""


def _fit(impl):
    from mtstudio.kernel.geometry_frame_fit import fit_wrap
    return fit_wrap(impl)


def _plates(name):
    def wrap(impl):
        return getattr(__import__('mtstudio.kernel.geometry_plate_parts', fromlist=['x']), name)(impl)
    return wrap


def _call(module, function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), function)(raw)
    return run


SOLIDS, S, STR, B = 'List<Solid>', 'Solid', 'String', 'Boolean'
BUILDERS = {'end_cap_plate': _call('geometry_plate_parts', 'make_cap_plate'), 'base_plate_plate': _call('geometry_plate_parts', 'make_foot_plate')}
EXTENDS = {
    'frameMember': ({'fitTo': SOLIDS, 'radii': 'Boolean'}, _fit),
    'customFrameMember': ({'fitTo': SOLIDS}, _fit),
    'endCap': ({'separate': B, 'plateMaterial': STR}, _plates('cap_wrap'), {'plate': S}),
    'basePlate': ({'separate': B, 'plateMaterial': STR}, _plates('foot_wrap'), {'plate': S}),
    'gusset': ({}, _plates('gusset_wrap')),
    'gussetAtFaces': ({}, _plates('gusset_wrap')),
}
