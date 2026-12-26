"""Dots or ribs laid evenly over a curved skin (geometry_skin_texture.py)."""
import math


def op_skin_texture(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, spec_of
    style, side, patch = (str(raw.get(key) or default).strip().lower() for key, default in (('style', 'dots'), ('side', 'raised'), ('patch', 'round')))
    for word, choices, name in ((style, ('dots', 'ribs'), 'style'), (side, ('raised', 'cut'), 'side'), (patch, ('round', 'square'), 'patch')):
        if word not in choices:
            raise ValueError(f'{name} must be {" or ".join(choices)}')
    sizes = {key: _num(raw.get(key), key, positive=True) for key in ('pitch', 'size', 'height', 'width', 'length')}
    if sizes['size'] > 0.95 * sizes['pitch']:
        raise ValueError(f'The {style} must be smaller than the pitch, or they run into each other: size {sizes["size"] * 1000:.3g} mm, pitch {sizes["pitch"] * 1000:.3g} mm')
    if sizes['height'] > sizes['size'] / 2:
        raise ValueError(f'The height may be at most half the size ({sizes["size"] * 500:.3g} mm)')
    way = [float(raw.get(key) or 0) for key in ('dx', 'dy', 'dz')]
    if math.hypot(*way) < 1e-9:
        raise ValueError('Give the direction the rows run in (dx, dy, dz)')
    return native_solid({'op': 'skin_texture', 'solid': spec_of(raw['solid']), 'at': list(_point(raw['at'], 'at')), 'way': way, 'style': style, 'side': side,
                                   'round': patch == 'round', **sizes})


def make_skin_texture(s):
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_skin_texture import texture
    return texture(build_shape(s['solid']), s)


L, R, T = 'Length', 'Real', 'String'
INPUTS = {'solid': 'Solid', 'at': 'Point', 'style': T, 'side': T, 'pitch': L, 'size': L, 'height': L, 'width': L, 'length': L, 'patch': T, 'dx': R, 'dy': R, 'dz': R}
KERNEL_OPS = {'skinTexture': (INPUTS, {'solid': 'Solid'}, {name: 'inputs.' + name for name in INPUTS}, op_skin_texture,
                              'Dots or ribs at an even spacing over a curved skin, raised or cut')}
BUILDERS = {'skin_texture': make_skin_texture}
