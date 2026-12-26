"""A form made into the two halves of a case (geometry_split_case.py; surfacing audit gap 14)."""
from mtstudio.kernel.ops.wiring import _op


def op_case_halves(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _unit, native_solid, spec_of
    from mtstudio.kernel.geometry_surface_recipes import recipe_of
    plane = raw.get('plane')
    if not isinstance(plane, dict):
        raise ValueError('Give the parting plane (plane): its normal is the way the halves come apart')
    zero = lambda name: _num(raw.get(name) or 0.0, name, nonnegative=True)      # noqa: E731
    spec = {'op': 'case_half', 'solid': spec_of(raw['solid']), 'origin': [float(c) for c in plane['origin']], 'normal': _unit([float(c) for c in plane['normal']], 'parting plane'),
            'wall': _num(raw.get('wall'), 'wall', positive=True), 'lip': zero('lip'), 'width': zero('lipWidth'), 'clearance': zero('clearance'),
            'seam': zero('seam'), 'seam_depth': zero('seamDepth')}
    if spec['lip'] and not spec['width']:
        spec['width'] = 0.4 * spec['wall']
    if spec['seam'] and not spec['seam_depth']:
        spec['seam_depth'] = 0.4 * spec['wall']
    if isinstance(raw.get('surface'), dict):
        spec['surface'] = recipe_of(raw['surface'], 'Case halves')
    return {name: _carry(native_solid({**spec, 'part': name}), raw['solid']) for name in ('lower', 'upper')}


_LAST = {}      # both halves come from one cut: the second is asked for right after the first


def make_case_half(s):
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_split_case import flat_sheet, split_case
    from mtstudio.kernel.geometry_surface_recipes import shape as recipe_shape
    key = repr(sorted((name, value) for name, value in s.items() if name != 'part'))
    if _LAST.get('key') != key:
        form = build_shape(s['solid'])
        sheet = recipe_shape(s['surface']) if s.get('surface') else flat_sheet(form, s['origin'], s['normal'])
        _LAST.update(key=key, halves=split_case(form, sheet, s['normal'], s['wall'], s['lip'], s['width'], s['clearance'], s['seam'], s['seam_depth']))
    return _LAST['halves'][('lower', 'upper').index(s['part'])]


S, L = 'Solid', 'Length'
KERNEL_OPS = {'caseHalves': _op({'solid': S, 'surface': 'Surface', 'plane': 'Plane', 'wall': L, 'lip': L, 'lipWidth': L, 'clearance': L, 'seam': L, 'seamDepth': L}, {'lower': S, 'upper': S},
                                op_case_halves, 'A form hollowed and parted in two along a sheet of any shape, with a lip, its groove and an even gap along the seam')}
BUILDERS = {'case_half': make_case_half}
