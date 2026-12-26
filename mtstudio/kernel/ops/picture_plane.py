"""A photo or drawing standing in the 3D view to model over: front, side and top together (surfacing audit gap 13). A record on a plane, never geometry."""
from mtstudio.kernel.ops.wiring import _op

# the way the view looks at you, and the picture's width direction, as you see it on the screen in that view
VIEWS = {'front': ((0, -1, 0), (1, 0, 0)), 'back': ((0, 1, 0), (-1, 0, 0)), 'right': ((1, 0, 0), (0, 1, 0)), 'left': ((-1, 0, 0), (0, -1, 0)),
         'top': ((0, 0, 1), (1, 0, 0)), 'bottom': ((0, 0, -1), (1, 0, 0))}


def op_picture_plane(raw):
    from mtstudio.kernel.geometry_decal import _rotate, asset_file
    from mtstudio.kernel.geometry_kernel import _num
    view = str(raw.get('view') or 'front').strip().lower()
    if view not in VIEWS:
        raise ValueError(f"view must be one of: {', '.join(VIEWS)}")
    source = str(raw.get('artwork') or '').strip()
    if source.lower().startswith('text:'):
        source = 'text:' + (source[5:].strip() or 'PICTURE')
    else:
        asset_file(source)
    known, share = _num(raw.get('knownLength') or 0.0, 'knownLength', nonnegative=True), float(raw.get('knownShare') or 0.0)
    if bool(known) != bool(share) or not 0 <= share <= 1:
        raise ValueError('To size the picture by something in it, give both its real length (knownLength) and the share of the picture width it takes (knownShare, 0 to 1)')
    width = known / share if known else _num(raw.get('width'), 'width', positive=True)
    opacity = _num(raw.get('opacity', 0.5), 'opacity', nonnegative=True)
    if opacity > 1:
        raise ValueError('opacity is 0 (invisible) to 1 (solid)')
    normal, u = (tuple(float(c) for c in way) for way in VIEWS[view])
    v = [normal[1] * u[2] - normal[2] * u[1], normal[2] * u[0] - normal[0] * u[2], normal[0] * u[1] - normal[1] * u[0]]
    across, up, behind = (_num(raw.get(name) or 0.0, name) for name in ('across', 'up', 'behind'))
    origin = [across * a + up * b - behind * n for a, b, n in zip(u, v, normal)]
    turned = _rotate(list(u), list(normal), _num(raw.get('rotation') or 0.0, 'rotation'))
    picture = {'origin': origin, 'normal': list(normal), 'u': turned, 'width': width, 'height': _num(raw.get('height') or 0.0, 'height', nonnegative=True),
               'source': source, 'opacity': opacity, 'color': '#111111', 'view': view}
    return {'plane': {'origin': origin, 'normal': list(normal), 'xDirection': list(u), 'picture': picture}, 'width': width}


L, R, T = 'Length', 'Real', 'String'
KERNEL_OPS = {'picturePlane': _op({'artwork': T, 'view': T, 'width': L, 'height': L, 'knownLength': L, 'knownShare': R, 'across': L, 'up': L, 'behind': L, 'rotation': 'Angle', 'opacity': R},
                                  {'plane': 'Plane', 'width': L}, op_picture_plane, 'A picture standing in the 3D view to model over')}
