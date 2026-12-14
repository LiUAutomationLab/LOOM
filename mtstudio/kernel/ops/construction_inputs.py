"""Tool guide audit, batch I (2026-12-09): inputs that had to be made first as raw construction data now come from what a CAD user already has.

  - Bent tube (and Pipes > Tube) and Revolved rib take `path`, a sketch path or 3D sketch, in place of typing the corner points (TG-144, TG-275, TG-040).
  - Evolved sweep takes `outline` (a closed sketch: its outer outline) and `section` (a sketch on the front plane: x out from the outline, z up)
    in place of its two point lists (TG-068).
  - Replace face: a clicked face to go to on the solid itself needs no target (TG-233).
  - Trim/extend takes a click on a flat face (`faceAt` on `faceSolid`) as the plane to run the member's end to, so no plane has to be made
    first (TG-280).

Each is an EXTENDS: the operation's name and every saved model stay, and with the new inputs left empty the result is as before. A path and
the point list it stands in for are not both given."""


def _straight_run(points, tolerance=1e-9):
    """The corners of a run of points: points lying on the straight line between their neighbours are dropped (a sketch path's samples of
    one line are its two ends, but two lines in a row along one direction leave a point in the middle)."""
    import math
    out = []
    for p in points:
        if out and math.dist(out[-1], p) <= tolerance:
            continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            ab, bp = [b[i] - a[i] for i in range(3)], [p[i] - b[i] for i in range(3)]
            cross = [ab[1] * bp[2] - ab[2] * bp[1], ab[2] * bp[0] - ab[0] * bp[2], ab[0] * bp[1] - ab[1] * bp[0]]
            if math.hypot(*cross) <= tolerance * max(math.hypot(*ab), math.hypot(*bp), 1e-12) and sum(ab[i] * bp[i] for i in range(3)) > 0:
                out[-1] = p
                continue
        out.append(list(p))
    return out


def curve_corners(curve, name='path'):
    """The corner points of a curve made of straight lines: a polyline's corners, or a sketch path's (its samples, with the points along a
    straight run left out). A sketch path with arcs or splines in it keeps their samples, which are too close together to bend at: the tool
    says so. Path flange reads its sketch path the same way."""
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe
    if isinstance(curve, dict) and curve.get('kind') == 'sketch path' and curve.get('points'):
        points = [list(map(float, p['coordinates'] if isinstance(p, dict) else p)) for p in curve['points']]
        return _straight_run(points), bool(curve.get('closed'))
    recipe = curve_recipe(curve, name)
    if recipe.get('mode') != 'polyline':
        raise ValueError(f'{name} must be straight lines (a polyline, or lines drawn in a sketch): each corner becomes a bend')
    return [list(p) for p in recipe['points']], bool(recipe.get('closed'))


def _points_of(curve, name, corners):
    """The points a curve stands for: its corners (curve_corners); with `corners` False, any other curve's points (a spline's, or its samples)."""
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe
    if corners or (isinstance(curve, dict) and curve.get('kind') == 'sketch path'):
        points, closed = curve_corners(curve, name)
    else:
        recipe = curve_recipe(curve, name)
        points, closed = [list(p) for p in recipe['points']], bool(recipe.get('closed'))
    if closed and len(points) > 2 and points[0] != points[-1]:
        points.append(points[0])
    return [{'coordinates': p} for p in points]


def _from_curve(pairs, corners=True):
    """wrap(impl): each (curve input, point-list input) pair fills the point list from the curve when the curve is given."""
    def wrap(impl):
        def run(raw):
            raw = dict(raw)
            for curve, points in pairs:
                if raw.get(curve):
                    if raw.get(points):
                        raise ValueError(f'Give {curve} (a sketch) or {points}, not both')
                    raw[points] = _points_of(raw[curve], curve, corners)
            return impl(raw)
        return run
    return wrap


def _plane_from_face(impl):
    """Trim/extend: a click on a flat face stands for the plane (the face's own plane, through the clicked point)."""
    def run(raw):
        if raw.get('faceAt'):
            if raw.get('plane') or raw.get('body') is not None:
                raise ValueError('Trim/extend takes the end to one thing: a clicked face, a plane or a body')
            if not isinstance(raw.get('faceSolid'), dict):
                raise ValueError('faceAt is a click on a face: give the body the face is on (faceSolid)')
            from mtstudio.kernel.geometry_kernel import op_plane_from_face
            at = raw['faceAt'] if isinstance(raw['faceAt'], list) else [raw['faceAt']]
            plane = op_plane_from_face({'solid': raw['faceSolid'], 'at': at[:1], 'origin': 'picked point', 'flip': False})
            raw = {**raw, 'plane': plane['plane']}
        return impl(raw)
    return run


def _target_is_own(impl):
    """Replace face (TG-233): the face to go to is clicked (targetAt) and its body fills target, but a face on the solid itself is not written
    as its own target by the panel (a body row does not repeat the solid worked on): with no target, the clicked face is on the solid."""
    def run(raw):
        if raw.get('targetAt') and not isinstance(raw.get('target'), dict) and not raw.get('plane'):
            raw = {**raw, 'target': raw.get('solid')}
        return impl(raw)
    return run


EXTENDS = {
    'bentTube': ({'path': 'Curve'}, _from_curve([('path', 'points')])),
    'revolvedRib': ({'path': 'Curve'}, _from_curve([('path', 'points')], corners=False)),
    'evolvedSweep': ({'outline': 'Curve', 'section': 'Curve'}, _from_curve([('outline', 'points'), ('section', 'profile')], corners=False)),
    'trimExtendMember': ({'faceSolid': 'Solid', 'faceAt': 'List<Point>'}, _plane_from_face),
    'replaceFace': ({}, _target_is_own),
}
