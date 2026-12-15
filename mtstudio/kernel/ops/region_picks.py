"""Regions of one sketch used by different features (gap audit SK-106): Revolve, Sweep and the lofts of sketches take the picks Extrude has (PF-022), so one sketch
can hold the outlines of several of them."""


def _regions(impl):
    def run(raw):
        if not raw.get('contours'):
            return impl({key: value for key, value in raw.items() if key != 'contours'})
        from mtstudio.kernel.geometry_part_feature_options import contours_wrap
        profile = raw['profile']
        normal = profile.get('normal') or _square_to(profile['points'])
        without = lambda given: impl({key: value for key, value in given.items() if key not in ('contours', 'plane')})      # the plane is only there for the picks
        return contours_wrap(without)({**raw, 'plane': {'normal': normal}})
    return run


def _lofted(impl):
    """A loft's sections lie on planes of their own: each pick is for the section whose plane it lies nearest to."""
    def run(raw):
        from mtstudio.kernel.geometry_part_feature_options import _pts, contours_wrap
        points, raw = _pts(raw, 'contours'), {key: value for key, value in raw.items() if key != 'contours'}
        if not points:
            return _outer_only(impl(raw), raw['profiles'])
        profiles, ways = list(raw['profiles']), []
        for profile in profiles:
            normal = profile.get('normal') or _square_to(profile['points'])
            size = sum(c * c for c in normal) ** 0.5
            ways.append(([c / size for c in normal], _on(profile)))
        picked = {}
        for number, point in enumerate(points, 1):
            gaps = [abs(sum((point[i] - at[i]) * n[i] for i in range(3))) for n, at in ways]
            near = min(range(len(gaps)), key=gaps.__getitem__)
            if sum(gap < gaps[near] + 1e-7 for gap in gaps) > 1:
                raise ValueError(f'Contours: point {number} lies as near to one section as to another. Click in the sketch it is meant for')
            picked.setdefault(near, []).append({'coordinates': list(point)})
        for index, own in picked.items():
            profiles[index] = contours_wrap(lambda given: given['profile'])({'profile': profiles[index], 'contours': own, 'plane': {'normal': ways[index][0]}})
        return _outer_only(impl({**raw, 'profiles': profiles}), profiles)
    return run


def _outer_only(result, profiles):
    """`result` with a warning when a section has more outlines than the one a loft goes through: its holes were left out without a word (2026-12-14)."""
    left = sum(len(profile.get('samples') or [0]) - 1 for profile in profiles if isinstance(profile, dict)) if isinstance(profiles, list) else 0
    if not left or not isinstance(result, dict):
        return result
    text = f"a loft goes through one outline of each section: {left} {'more outline is' if left == 1 else 'more outlines are'} left out (holes, or shapes beside it). " \
           'For a hole, loft its outlines too and cut that body out; or click the region to use under Selected contours'
    return {**result, 'warnings': [*(result.get('warnings') or []), text]}


def _loft_solid(impl):
    return lambda raw: _outer_only(impl(raw), raw.get('profiles'))


def _on(profile):
    """A place on a profile."""
    if profile.get('loops'):
        from mtstudio.kernel.geometry_kernel import _num
        return [_num(c, 'profile') for c in profile['loops'][0][0]['a']]
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    return list(polygon_coordinates(profile['points'])[0])


def _square_to(points):
    """The normal of a flat outline of points."""
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    ring = [list(p) for p in polygon_coordinates(points)]
    return [sum((a[(i + 1) % 3] - b[(i + 1) % 3]) * (a[(i + 2) % 3] + b[(i + 2) % 3]) for a, b in zip(ring, ring[1:] + ring[:1])) for i in range(3)]


EXTENDS = {name: ({'contours': 'List<Point>'}, _regions) for name in ('revolveProfile', 'sweepProfile')}
EXTENDS['loftSolid'] = ({}, _loft_solid)
EXTENDS.update({name: ({'contours': 'List<Point>'}, _lofted) for name in ('loftSketches', 'loftOptions', 'guidedLoft')})
