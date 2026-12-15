"""Small explicit port type system: item or ordered list, with no implicit matching."""
import re

SCALARS = {'Length': 'length', 'Area': 'area', 'Volume': 'volume', 'Angle': 'angle', 'Integer': 'scalar', 'Real': 'scalar', 'Ratio': 'scalar'}
TYPE_OF = {'length': 'Length', 'area': 'Area', 'volume': 'Volume', 'angle': 'Angle', 'scalar': 'Real'}
_POWER = {'scalar': 0, 'length': 1, 'area': 2, 'volume': 3}
_OF_POWER = ['scalar', 'length', 'area', 'volume']


def product_dimension(operator, left, right):
    """The dimension of left * right or left / right, or None when MT has no such quantity. A plain number scales anything; lengths,
    areas and volumes multiply and divide as powers of length (length x length is an area, a volume / an area is a length), up to a
    volume. The one rule: mt_compute (running) and mt_iteration (checking before it runs) both use it."""
    if operator == '*':
        if 'scalar' in (left, right):
            return right if left == 'scalar' else left
        if left in _POWER and right in _POWER and _POWER[left] + _POWER[right] <= 3:
            return _OF_POWER[_POWER[left] + _POWER[right]]
        return None
    if right == 'scalar':
        return left
    if left == right:
        return 'scalar'
    if left in _POWER and right in _POWER and _POWER[left] >= _POWER[right]:
        return _OF_POWER[_POWER[left] - _POWER[right]]
    return None
ELEMENTS = set(SCALARS) | {'Boolean', 'String', 'Item', 'Result', 'Station', 'Profile', 'Point', 'Plane', 'Surface', 'Line', 'Curve', 'Geometry',
    'GeometryCollection', 'SolidCollection', 'Solid', 'ClosedProfile', 'SplineCurve', 'Line3D', 'Line2D',
    'Circle', 'Arc', 'Axis', 'Point3D', 'Direction3D', 'Direction', 'PlaneSelection', 'Port', 'Route', 'Cursor', 'Size'}

# The trusted implementation's type contract is checked against each MT declaration.
NATIVE_CONTRACTS = {
    'planarSurface': ({'profile':'ClosedProfile'},{'surface':'Surface'}),
    'bilinearSurface': ({p:'Point' for p in ['p00','p10','p01','p11']},{'surface':'Surface'}),
    'surfacePointNormal': ({'surface':'Surface','u':'Real','v':'Real'},{'point':'Point','normal':'List<Real>'}),
    'interpolatedCurve': ({'points':'List<Point>'},{'curve':'Curve'}),
    'polyline': ({'points':'List<Point>'},{'curve':'Curve'}),
    'sphere': ({'center':'Point','radius':'Length','diameter':'Length','operation':'String','targets':'List<Solid>'},{'solid':'Solid'}),
    'cylinder': ({'axis':'Line','radius':'Length','diameter':'Length','operation':'String','targets':'List<Solid>','axisSolid':'Solid','axisAt':'List<Point>','height':'Length'},{'solid':'Solid'}),
    'closedPolygonProfile': ({'points':'List<Point>'},{'profile':'ClosedProfile'}),
    'extrudeClosedProfile': ({'profile':'ClosedProfile','plane':'Plane','distance':'Length','flip':'Boolean','fromPlane':'List<Plane>','startOffset':'Length','operation':'String','targets':'List<Solid>'},{'solid':'Solid'}),
    'lineBetweenPoints': ({'startPoint':'Point','endPoint':'Point'},{'line':'Line'}),
    'collectionMap': ({'items': 'List<Item>', 'itemType': 'Type', 'method': 'Method', 'bindings': 'Bindings'}, {'results': 'List<Result>'}),
    'collectionCount': ({'items': 'List<Item>', 'itemType': 'Type'}, {'count': 'Integer'}),
    'addReal': ({'left': 'Real', 'right': 'Real'}, {'sum': 'Real'}),
    'multiplyReal': ({'left': 'Real', 'right': 'Real'}, {'product': 'Real'}),
    'subtractInteger': ({'left': 'Integer', 'right': 'Integer'}, {'difference': 'Integer'}),
    'divideInteger': ({'numerator': 'Integer', 'denominator': 'Integer'}, {'quotient': 'Real'}),
    'scaleAngle': ({'angle': 'Angle', 'factor': 'Real'}, {'scaled': 'Angle'}),
    'sine': ({'angle': 'Angle'}, {'value': 'Real'}),
    'pointXYZ': ({'x': 'Length', 'y': 'Length', 'z': 'Length'}, {'point': 'Point'}),
    'pointOffset': ({'referencePoint': 'Point', 'dx': 'Length', 'dy': 'Length', 'dz': 'Length'}, {'point': 'Point'}),
    'planeThroughPointNormal': ({'point': 'Point', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real'}, {'plane': 'Plane'}),
    'circleProfile': ({'centerPoint': 'Point', 'plane': 'Plane', 'radius': 'Length'}, {'profile': 'Profile'}),
    'scaleLength': ({'length': 'Length', 'factor': 'Real'}, {'scaled': 'Length'}),
    'loftSurface': ({'profiles': 'List<Profile>'}, {'surface': 'Surface'}),
}


from mtstudio.kernel.geometry_kernel import NATIVE_CONTRACTS as _KERNEL_CONTRACTS
NATIVE_CONTRACTS.update(_KERNEL_CONTRACTS)


def port_type(kind, type_parameters=()):
    from mtstudio.language.mt_types import split_type
    name, args = split_type(kind)
    if name == 'Method' and args:
        if len(args) not in {2,3}: raise ValueError('Method requires item, optional context, and result types')
        for arg in args: port_type(arg, type_parameters)
        return {'shape': 'method', 'element_type': kind, 'arguments': args, 'matching': 'strict', 'unit': None}
    if name == 'List':
        if len(args) != 1: raise ValueError('List requires one element type')
        element, nested = split_type(args[0])
        if nested and element != 'List':raise ValueError('Only ordered List can nest inside a collection port')
        if not nested and element not in ELEMENTS | set(type_parameters):
            raise ValueError('Unsupported list element type ' + element)
        child=port_type(args[0],type_parameters)
        rank=1+(child.get('rank',1) if child['shape']=='list' else 0)
        if rank>4:raise ValueError('Collection ports support at most four list levels')
        return {'shape': 'list', 'element_type': args[0], 'ordered': True, 'matching': 'strict',
                'unit': child['unit'], **({'rank':rank,'leaf_type':child.get('leaf_type',child['element_type'])} if nested else {})}
    if args: raise ValueError('Unsupported MT type constructor ' + name)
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
    return kind.startswith('List<') or kind in SCALARS or kind in {'Boolean','String'}


def dimension(kind):
    return SCALARS.get(kind, None)


# A Port is a Point that also knows its direction and size, and a Route is a Curve that also knows its ports and radius: they go wherever the plainer type does.
SUBTYPES = {('Port', 'Point'), ('Route', 'Curve'), ('Cursor', 'Point')}


def compatible(source, target):
    # No automatic scalar broadcast, unit conversion across dimensions or list flattening.
    source, target = ('String' if name == 'Text' else name for name in (source, target))      # Text is another name for String
    return source == target or source in {'Integer', 'Ratio'} and target == 'Real' or (source, target) in SUBTYPES
