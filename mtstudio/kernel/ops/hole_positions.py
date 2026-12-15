"""Hole Wizard positions and side countersinks (Audit PF-006, 2026-12-08): as SolidWorks' Hole Wizard has a Type tab and a Positions tab, one
HoleWizard now cuts its hole at `at` and at every point of `positions` (sketch points or clicks), and both hole operations take a near-side and a
far-side countersink. Added to the existing operations (EXTENDS: names and saved models stay): with positions empty and the countersinks at 0 the
operation runs exactly as before. The countersinks themselves are cut in geometry_hardware (_side_sinks, _hole_tool_specs)."""

SINKS = {'nearSink': 'Length', 'farSink': 'Length'}


def _same_place(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) <= 1e-14


def positions_wrap(impl):
    """Hole wizard at several positions: `at` (placed from two edges when edgeAt is given) and every point of `positions`, cut as one hole series
    (one boolean, one record per hole). A position that repeats `at` is cut once."""
    def run(raw):
        points = list(raw.get('positions') or [])
        if not points:
            return impl(raw)
        from mtstudio.kernel.geometry_kernel import KERNEL, _num, _point, picked_point, shape_of
        from mtstudio.kernel.geometry_model_options import _pts
        from mtstudio.kernel.geometry_placed_features import point_from_edges
        first = raw['at']
        edges = _pts(raw, 'edgeAt')
        if edges:   # the first hole dimensioned from two edges; the other positions are where they are
            distances = [_num(d, 'edgeDistances') for d in raw.get('edgeDistances') or []]
            placed, _ = point_from_edges(shape_of(raw['solid']), picked_point(first), edges, distances)
            first = {'coordinates': placed}
        kept, seen = [first], [list(_point(first, 'at'))]
        for point in points:
            where = list(_point(point, 'positions'))
            if not any(_same_place(where, other) for other in seen):
                kept.append(point)
                seen.append(where)
        series = {key: value for key, value in raw.items() if key not in ('positions', 'edgeAt', 'edgeDistances')}
        return KERNEL['holeSeries'][3]({**series, 'at': kept})
    return run


EXTENDS = {
    'holeWizard': ({'positions': 'List<Point>', **SINKS}, positions_wrap),
    'holeSeries': (dict(SINKS), lambda impl: impl),    # the series reads the countersinks in each hole's plan, as the wizard does
}
