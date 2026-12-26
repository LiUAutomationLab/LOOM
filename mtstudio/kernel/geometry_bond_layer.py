"""The layer in a joint that is glued, brazed, soldered or sealed (gap audit 2026-12-13, TR-045), and simple welds (TR-044).

A bond layer fills the room between two faces that were modelled a gap apart: two flat faces that look at each other, over the area they share, or a round part in
its bore, over the length they share. It is a body of its own with the gap, the area and the mass, and it carries a weld record of type "surface", so the weld
table lists it and a drawing marks it with the two lines of the surface joint of ISO 2553. A drawing needs no other note for a bond than its process.

A simple weld keeps the whole record of a weld (size, length, process, number) and is drawn as a 1 mm thin line in the corner of the seam, so that it adds almost
no metal to a large frame and nothing runs into it.
"""
from __future__ import annotations

import math

MM = 1000.0
PACK = 'bond_layers.json'
KINDS = ('adhesive', 'brazing', 'soldering', 'sealant')
LINE = 0.001      # the leg a simple weld is drawn with, metres


def _side(solid, pick, name):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.geometry_kernel import _face_normal, _facing_of, _point, _select_faces, shape_of
    faces = _select_faces(shape_of(solid), '', [list(_point(pick, name))], _facing_of([pick]))
    if len(faces) != 1:
        raise ValueError(f'{name}: click on one face of the part (the point names {len(faces)} faces)')
    surface = BRepAdaptor_Surface(faces[0])
    if surface.GetType() == GeomAbs_Plane:
        place = surface.Plane().Location()
        return {'face': faces[0], 'flat': (list(_face_normal(faces[0])), [place.X(), place.Y(), place.Z()])}
    if surface.GetType() == GeomAbs_Cylinder:
        cylinder = surface.Cylinder()
        place, way = cylinder.Axis().Location(), cylinder.Axis().Direction()
        place, way = [place.X(), place.Y(), place.Z()], [way.X(), way.Y(), way.Z()]
        return {'face': faces[0], 'round': (place, way, cylinder.Radius()), 'bore': (faces[0].Orientation() == TopAbs_REVERSED) == cylinder.Position().Direct()}
    raise ValueError(f'{name}: that face is neither flat nor round; a bond layer lies between two flat faces or round a part in its bore')


def _span(side, place, way):
    """How far a round face runs along an axis."""
    from mtstudio.kernel.geometry_frame import _dot, _face_corners, _sub
    along = [_dot(_sub(p, place), way) for p in _face_corners(side['face'])]
    return min(along), max(along)


def make_bond_flat(s):
    """What both faces see of each other: each face run across the gap, and the part the two runs share, less the parts themselves."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _select_faces, build_shape
    runs = []
    for key, sign in (('a', 1.0), ('b', -1.0)):
        face = _select_faces(build_shape(s[key]), '', [s['at_' + key]], [[sign * c for c in s['way']]])[0]
        runs.append(BRepPrimAPI_MakePrism(face, gp_Vec(*[sign * s['gap'] * c for c in s['way']])).Shape())
    shape = _boolean_shape('intersection', *runs)
    return shape


def make_bond_round(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, build_shape
    ring = [build_shape({'op': 'cylinder', 'start': s['start'], 'end': s['end'], 'radius': s[key]}) for key in ('outer', 'inner')]
    shape = _boolean_shape('difference', *ring)
    return shape


def op_bond_layer(raw):
    from mtstudio.kernel.geometry_frame import _add, _dot, _mul, _sub
    from mtstudio.kernel.geometry_kernel import _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_specs import _pack
    kind = str(raw.get('kind') or KINDS[0]).strip()
    if kind not in KINDS:
        raise ValueError(f'kind is one of {", ".join(KINDS)} (got {kind})')
    a, b = _side(raw['solid'], raw['faceA'], 'faceA'), _side(raw['other'], raw['faceB'], 'faceB')
    if ('flat' in a) != ('flat' in b):
        raise ValueError('Click two flat faces that look at each other, or a round part and its bore')
    if 'flat' in a:
        (n_a, on_a), (n_b, on_b) = a['flat'], b['flat']
        if _dot(n_a, n_b) > -0.99999:
            raise ValueError('The two faces do not look at each other: click the face of each part that the layer lies against')
        gap = _dot(_sub(on_b, on_a), n_a)
        _open(gap)
        spec = {'op': 'bond_flat', 'a': spec_of(raw['solid']), 'b': spec_of(raw['other']), 'at_a': list(_point(raw['faceA'], 'faceA')), 'at_b': list(_point(raw['faceB'], 'faceB')), 'way': n_a, 'gap': gap}
        middle = None
    else:
        if a['bore'] == b['bore']:
            raise ValueError('Click the outside of the round part and the bore it sits in')
        inner, outer = (b, a) if a['bore'] else (a, b)
        (place, way, radius), (place_2, way_2, radius_2) = inner['round'], outer['round']
        away = _sub(place_2, place)
        off = math.dist(away, _mul(_dot(away, way), way))
        gap = radius_2 - radius
        _open(gap)
        if abs(_dot(way, way_2)) < 0.999999 or off > 1e-6:
            raise ValueError(f'The round part does not stand in the middle of its bore ({MM * off:.3g} mm off): mate the two on one axis first')
        (low, high), (low_2, high_2) = _span(inner, place, way), _span(outer, place, way)
        low, high = max(low, low_2), min(high, high_2)
        if high - low < 1e-6:
            raise ValueError('The round part does not reach into the bore')
        spec = {'op': 'bond_round', 'start': _add(place, _mul(low, way)), 'end': _add(place, _mul(high, way)), 'inner': radius, 'outer': radius_2}
        middle = (radius + radius_2) / 2
    try:
        solid = native_solid(spec)
    except ValueError as error:
        raise ValueError('The two faces have no area that lies opposite each other: there is nothing to bond') from error
    volume = _volume(shape_of(solid))
    area = volume / gap if middle is None else 2 * math.pi * middle * (high - low)
    row = _pack(PACK)[kind]
    solid['properties'] = {'Weld size': f'{MM * gap:.3g} mm', 'Weld length': '', 'Weld type': 'surface', 'Process': str(raw.get('product') or '').strip() or kind.capitalize(),
                           'Bond area': f'{area * 1e6:.1f} mm2', 'Gap': f'{MM * gap:.3g} mm', 'Name': f'{kind.capitalize()} layer'}
    solid['density'] = float(raw.get('density') or 0.0) or float(row['density'])
    solid['color'] = row['colour']
    least, most = row.get('gapMin'), row.get('gapMax')
    if least is not None and not least - 1e-6 <= MM * gap <= most + 1e-6:
        solid['warnings'] = [*(solid.get('warnings') or []), f'The gap is {MM * gap:.3g} mm and {kind} usually takes {least:g} to {most:g} mm: check the data sheet of the product']
    return {'solid': solid, 'area': area}


def _open(gap):
    if gap < -1e-7:
        raise ValueError(f'The two parts run {-MM * gap:.3g} mm into each other: move them apart by the thickness of the layer')
    if gap < 1e-6:
        raise ValueError('The two faces touch, so there is no room for a layer: move one part away by its thickness, such as 0.1 mm')
    if gap > 0.02:
        raise ValueError(f'The two faces are {MM * gap:.4g} mm apart: a bond layer is at most 20 mm thick')


def _volume(shape):
    from mtstudio.kernel.geometry_contact_weld import _volume as measure
    return measure(shape)


# ---------------------------------------------------------------- simple welds
def simple_wrap(impl):
    """A fillet weld with `simple`: worked out as ever, then drawn as a thin line in the corner of its seam."""
    def run(raw):
        if raw.get('simple') is not True:
            return impl(raw)
        result = impl(raw)
        if isinstance(result, dict) and not result.get('build') and 'properties' not in result:
            return {key: [_thin(item) for item in value] if isinstance(value, list) else _thin(value) if isinstance(value, dict) else value for key, value in result.items()}
        return _thin(result)
    return run


def _thin(bead):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    spec = spec_of(bead)
    if spec.get('op') not in ('weld', 'contact_weld') or 'Weld size' not in (bead.get('properties') or {}):
        return bead
    small = {**spec, 'size': min(LINE, spec['size'])}
    if spec.get('cuts'):      # its ends are cut on the same slope
        small['cuts'] = [[cut * small['size'] / spec['size'] for cut in end] for end in spec['cuts']]
    made = _carry(_same_edge(small, bead) if spec['op'] == 'contact_weld' else native_solid(small), bead)
    made['properties'] = {**bead['properties'], 'Weld look': 'simple'}
    return made


def _same_edge(spec, bead):
    """The thin bead on the edge this bead runs along. A thin one may fit on edges where the full one does not, so its number can differ."""
    from mtstudio.kernel.geometry_contact_weld import _bead_seams, _pair_key
    from mtstudio.kernel.geometry_kernel import native_solid
    middle = lambda solid: [(solid['bounds'][k] + solid['bounds'][k + 3]) / 2 for k in range(3)]
    thin = [native_solid({**spec, 'index': k}) for k in range(len(_bead_seams(_pair_key(spec))))]
    return min(thin, key=lambda solid: math.dist(middle(solid), middle(bead)), default=bead)


def filler_mass(properties, density):
    """The mass of weld metal of a simple weld, from its record: half the leg squared along its length."""
    read = lambda key: float(str(properties.get(key) or '0').split()[0]) / MM
    return read('Weld size') ** 2 / 2 * read('Weld length') * density
