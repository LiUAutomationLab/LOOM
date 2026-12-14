"""Small explicit port type system: item or ordered list, with no implicit matching."""
import re

SCALARS = {'Length': 'length', 'Angle': 'angle', 'Integer': 'scalar', 'Real': 'scalar', 'Ratio': 'scalar'}
ELEMENTS = set(SCALARS) | {'Boolean', 'String', 'Item', 'Result', 'Station', 'Profile', 'Point', 'Plane', 'Surface', 'Line', 'Curve', 'Geometry',
    'GeometryCollection', 'SolidCollection', 'Solid', 'ClosedProfile', 'SplineCurve', 'Line3D', 'Line2D',
    'Circle', 'Arc', 'Axis', 'Point3D', 'Direction3D', 'Direction', 'PlaneSelection',
    'PlanarFrame', 'WingInstance', 'WingRibTarget', 'WingOverride', 'WingRibOverride', 'WingSettings', 'WingRibSettings'}
from mt_robot_records import ROBOT_SCHEMAS
ELEMENTS.update(ROBOT_SCHEMAS)
from mt_fixture_records import FIXTURE_SCHEMAS
ELEMENTS.update(FIXTURE_SCHEMAS)

# The trusted implementation's type contract is checked against each MT declaration.
NATIVE_CONTRACTS = {
    'solidBounds': ({'solid':'Solid'},{'minimum':'Point','maximum':'Point'}),
    'booleanIntersectionParts': ({'target':'Solid','tool':'Solid'},{'solids':'List<Solid>'}),
    'booleanDifferenceParts': ({'target':'Solid','tool':'Solid'},{'solids':'List<Solid>'}),
    'interpolatingSpline': ({'points':'List<Point>'},{'spline':'SplineCurve'}),
    'curvePoint': ({'curve':'SplineCurve','parameter':'Real'},{'point':'Point'}),
    'transformSpline': ({'curve':'SplineCurve','factors':'List<Real>','origin':'Point'},{'spline':'SplineCurve'}),
    'trimSpline': ({'curve':'SplineCurve','start':'Real','end':'Real'},{'spline':'SplineCurve'}),
    'nativeSectionLoft': ({'sections':'List<List<SplineCurve>>','reversed':'List<Boolean>','maxDegree':'Integer','tolerance':'Length'},{'solid':'Solid'}),
    'placeSolidInFrame': ({'solid':'Solid','origin':'Point','axes':'List<List<Real>>'},{'solid':'Solid'}),
    'scaleSolid': ({'solid': 'Solid', 'factors': 'List<Real>'}, {'solid': 'Solid'}),
    'bezierCurve': ({'controlPoints': 'List<Point>'}, {'spline': 'SplineCurve'}),
    'bezierSurface': ({'controlPoints': 'List<List<Point>>'}, {'surface': 'Surface'}),
    'sweepSection': ({'path': 'List<SplineCurve>', 'section': 'List<Point>'}, {'solid': 'Solid'}),
    'booleanUnion': ({'target': 'Solid', 'tool': 'Solid'}, {'solid': 'Solid'}),
    'booleanIntersection': ({'target': 'Solid', 'tool': 'Solid'}, {'solid': 'Solid'}),
    'booleanDifference': ({'target': 'Solid', 'tool': 'Solid'}, {'solid': 'Solid'}),
    'clipSolidByPlane': ({'solid':'Solid','plane':'Plane','keepPositive':'Boolean'},{'result':'Solid'}),
    'closedSurfaceSolid': ({'surfaces':'List<Surface>','sewingTolerance':'Length'},{'solid':'Solid'}),
    'placeSolidInXY': ({'solid': 'Solid', 'origin': 'Point', 'heading': 'Angle'}, {'solid': 'Solid'}),
    'planarSplineFace': ({'boundaryCurves':'List<SplineCurve>','reversed':'List<Boolean>'},{'surface':'Surface'}),
    'ruledSplineSurface': ({'first':'SplineCurve','second':'SplineCurve'},{'surface':'Surface'}),
    'arcCurve': ({'centerPoint':'Point','plane':'Plane','radius':'Length','startAngle':'Angle','endAngle':'Angle'},{'arc':'SplineCurve'}),
    'thickenSurface': ({'surfaces':'List<Surface>','thickness':'Length','towardPoint':'Point'},{'solid':'Solid'}),
    'planarSurface': ({'profile':'ClosedProfile'},{'surface':'Surface'}),
    'bilinearSurface': ({p:'Point' for p in ['p00','p10','p01','p11']},{'surface':'Surface'}),
    'surfacePointNormal': ({'surface':'Surface','u':'Real','v':'Real'},{'point':'Point','normal':'List<Real>'}),
    'interpolatedCurve': ({'points':'List<Point>'},{'curve':'Curve'}),
    'polyline': ({'points':'List<Point>'},{'curve':'Curve'}),
    'sphere': ({'center':'Point','radius':'Length'},{'solid':'Solid'}),
    'cylinder': ({'axis':'Line','radius':'Length'},{'solid':'Solid'}),
    'closedPolygonProfile': ({'points':'List<Point>'},{'profile':'ClosedProfile'}),
    'extrudeClosedProfile': ({'profile':'ClosedProfile','plane':'Plane','distance':'Length'},{'solid':'Solid'}),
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


def port_type(kind, type_parameters=()):
    from mt_types import split_type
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


def compatible(source, target):
    # No automatic scalar broadcast, unit conversion across dimensions or list flattening.
    return source == target or source in {'Integer', 'Ratio'} and target == 'Real'
