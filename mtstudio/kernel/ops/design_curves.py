"""Curves a designer starts a surface from, and the drafted wall of a moulded part (geometry_design_curves.py)."""


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_design_curves
        return getattr(geometry_design_curves, name)(raw)
    return run


def _solid_or_surface(impl):
    from mtstudio.kernel.geometry_surface_move import reads_surface
    return reads_surface(('solid', 'surface'))(impl)


def _draft_wall(raw):
    from mtstudio.kernel.geometry_kernel import _num, _unit, native_solid, spec_of
    angle = _num(raw.get('angle'), 'angle', positive=True)
    return native_solid({'op': 'draft_wall', 'solid': spec_of(raw['solid']), 'origin': [float(c) for c in raw['plane']['origin']],
                         'normal': _unit([float(c) for c in raw['plane']['normal']], 'parting plane'), 'angle': angle})


def _make_draft_wall(s):
    import math
    from mtstudio.kernel.geometry_design_curves import draft_wall
    from mtstudio.kernel.geometry_kernel import build_shape
    return draft_wall(build_shape(s['solid']), s['origin'], s['normal'], math.degrees(s['angle']))


def _routing(names):
    return {name: 'inputs.' + name for name in names}


C, R, S = 'Curve', 'Real', 'String'
TWO_VIEW = {'first': C, 'second': C, 'firstPlane': 'Plane', 'secondPlane': 'Plane'}
BLEND = {'first': C, 'second': C, 'continuity': S, 'firstEnd': S, 'secondEnd': S, 'firstPull': R, 'secondPull': R}
DRAFT = {'solid': 'Solid', 'surface': 'Surface', 'angle': 'Angle', 'dx': R, 'dy': R, 'dz': R}
WALL = {'solid': 'Solid', 'plane': 'Plane', 'angle': 'Angle'}

KERNEL_OPS = {
    'twoViewCurve': (TWO_VIEW, {'curve': C, 'length': 'Length', 'loops': 'Integer'}, _routing(TWO_VIEW), _call('op_two_view_curve'),
                     'The space curve that two flat drawings show from two sides'),
    'blendCurve': (BLEND, {'curve': C}, _routing(BLEND), _call('op_blend_curve'), 'A curve joining two others, tangent or with the same curvature at each end'),
    'draftCurve': (DRAFT, {'curve': C, 'length': 'Length', 'loops': 'Integer'}, _routing(DRAFT), _solid_or_surface(_call('op_draft_curve')),
                   'The line on a skin where it leans by an angle to the pull: the parting line of a mould at 0'),
    'draftWall': (WALL, {'solid': 'Solid'}, _routing(WALL), _draft_wall, 'The skin below the draft angle made a straight drafted wall down to the parting plane'),
}

BUILDERS = {'draft_wall': _make_draft_wall}
