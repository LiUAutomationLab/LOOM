"""Small explicit port type system: item or ordered list, with no implicit matching."""
import re

SCALARS = {'Length': 'length', 'Angle': 'angle', 'Integer': 'scalar', 'Real': 'scalar', 'Ratio': 'scalar'}
ELEMENTS = set(SCALARS) | {'Station', 'Profile', 'Point', 'Plane', 'Surface', 'Line', 'Curve', 'Geometry',
    'GeometryCollection', 'SolidCollection', 'Solid', 'ClosedProfile', 'SplineCurve', 'Line3D', 'Line2D',
    'Circle', 'Arc', 'Axis', 'Point3D', 'Direction3D', 'Direction', 'PlaneSelection'}

# The trusted implementation's type contract is checked against each MT declaration.
NATIVE_CONTRACTS = {
    'scaleLength': ({'length': 'Length', 'factor': 'Real'}, {'scaled': 'Length'}),
    'linearStations': ({'count': 'Integer', 'length': 'Length', 'radius': 'Length', 'variation': 'Ratio'},
        {'stations': 'List<Station>', 'positions': 'List<Length>', 'radii': 'List<Length>', 'count': 'Integer'}),
    'stationPairs': ({'positions': 'List<Length>', 'radii': 'List<Length>'}, {'stations': 'List<Station>'}),
    'sortStations': ({'stations': 'List<Station>'}, {'stations': 'List<Station>'}),
    'circularSections': ({'stations': 'List<Station>'}, {'profiles': 'List<Profile>'}),
    'loftSurface': ({'profiles': 'List<Profile>'}, {'surface': 'Surface'}),
}


def port_type(kind):
    match = re.fullmatch(r'List<([A-Za-z_]\w*)>', kind)
    if match:
        if match[1] not in ELEMENTS:
            raise ValueError(f'Unsupported list element type {match[1]}')
        return {'shape': 'list', 'element_type': match[1], 'ordered': True, 'matching': 'strict',
                'unit': {'Length': 'm', 'Angle': 'rad'}.get(match[1])}
    if not re.fullmatch(r'[A-Za-z_]\w*', kind):
        raise ValueError(f'Unsupported port type {kind}')
    return {'shape': 'item', 'element_type': kind, 'matching': 'strict',
            'unit': {'Length': 'm', 'Angle': 'rad'}.get(kind)}


def is_value_type(kind):
    return kind.startswith('List<') or kind in SCALARS


def dimension(kind):
    return SCALARS.get(kind, None)


def compatible(source, target):
    # No automatic scalar broadcast, unit conversion across dimensions or list flattening.
    return source == target or source in {'Integer', 'Ratio'} and target == 'Real'
