"""Declared preview/kernel support, separate from catalogue availability."""
SUPPORTED = {'pointXYZ', 'pointOffset', 'lineEndpoint', 'lineBetweenPoints',
             'angleNormalLine', 'planeThroughPointNormal', 'groupGeometry', 'scaleLength',
             'addReal', 'multiplyReal', 'subtractInteger', 'divideInteger', 'scaleAngle', 'sine'}
PARTIAL = {'createSpline', 'createClosedProfile', 'circleProfile'}

# Intrinsic argument routing is fixed by the selected primitive contract. Extra
# modelling expressions belong on module inputs, not in an ignored backend block.
INTRINSIC_ARGUMENTS = {
    'solidBounds': {'solid':'inputs.solid'},
    'booleanIntersectionParts': {'target':'inputs.target','tool':'inputs.tool'},
    'booleanDifferenceParts': {'target':'inputs.target','tool':'inputs.tool'},
    'interpolatingSpline': {'points':'inputs.points'},
    'curvePoint': {k:'inputs.'+k for k in ['curve','parameter']},
    'transformSpline': {k:'inputs.'+k for k in ['curve','factors','origin']},
    'trimSpline': {k:'inputs.'+k for k in ['curve','start','end']},
    'nativeSectionLoft': {k:'inputs.'+k for k in ['sections','reversed','maxDegree','tolerance']},
    'placeSolidInFrame': {k:'inputs.'+k for k in ['solid','origin','axes']},
    'scaleSolid': {'solid': 'inputs.solid', 'factors': 'inputs.factors'},
    'bezierCurve': {'controlPoints': 'inputs.controlPoints'},
    'bezierSurface': {'controlPoints': 'inputs.controlPoints'},
    'sweepSection': {'path': 'inputs.path', 'section': 'inputs.section'},
    'booleanUnion': {'target': 'inputs.target', 'tool': 'inputs.tool'},
    'booleanIntersection': {'target': 'inputs.target', 'tool': 'inputs.tool'},
    'booleanDifference': {'target': 'inputs.target', 'tool': 'inputs.tool'},
    'clipSolidByPlane': {name:'inputs.'+name for name in ['solid','plane','keepPositive']},
    'closedSurfaceSolid': {name:'inputs.'+name for name in ['surfaces','sewingTolerance']},
    'placeSolidInXY': {name: 'inputs.' + name for name in ('solid', 'origin', 'heading')},
    'planarSplineFace': {name:'inputs.'+name for name in ['boundaryCurves','reversed']},
    'ruledSplineSurface': {name:'inputs.'+name for name in ['first','second']},
    'arcCurve': {name:'inputs.'+name for name in ['centerPoint','plane','radius','startAngle','endAngle']},
    'thickenSurface': {name:'inputs.'+name for name in ['surfaces','thickness','towardPoint']},
    'planarSurface': {'profile':'inputs.profile'},
    'bilinearSurface': {name:'inputs.'+name for name in ['p00','p10','p01','p11']},
    'surfacePointNormal': {name:'inputs.'+name for name in ['surface','u','v']},
    'interpolatedCurve': {'points':'inputs.points'},
    'polyline': {'points':'inputs.points'},
    'sphere': {'center':'inputs.center','radius':'inputs.radius'},
    'cylinder': {'axis':'inputs.axis','radius':'inputs.radius'},
    'closedPolygonProfile': {'points':'inputs.points'},
    'extrudeClosedProfile': {'profile':'inputs.profile','plane':'inputs.plane','distance':'inputs.distance'},
    'collectionMap': {name: 'inputs.' + name for name in ('items', 'itemType', 'method', 'bindings')},
    'collectionCount': {'items': 'inputs.items', 'itemType': 'inputs.itemType'},
    'addReal': {'left': 'inputs.left', 'right': 'inputs.right'},
    'multiplyReal': {'left': 'inputs.left', 'right': 'inputs.right'},
    'subtractInteger': {'left': 'inputs.left', 'right': 'inputs.right'},
    'divideInteger': {'numerator': 'inputs.numerator', 'denominator': 'inputs.denominator'},
    'scaleAngle': {'angle': 'inputs.angle', 'factor': 'inputs.factor'},
    'sine': {'angle': 'inputs.angle'},
    'pointXYZ': {'x': 'inputs.x', 'y': 'inputs.y', 'z': 'inputs.z'},
    'pointOffset': {'referencePoint': 'inputs.referencePoint', 'dx': 'inputs.dx', 'dy': 'inputs.dy', 'dz': 'inputs.dz'},
    'lineEndpoint': {'line': 'inputs.line'},
    'lineBetweenPoints': {'start': 'inputs.startPoint', 'end': 'inputs.endPoint'},
    'planeThroughPointNormal': {'point': 'inputs.point', 'normal': '[inputs.nx, inputs.ny, inputs.nz]'},
    'angleNormalLine': {'start': 'inputs.startPoint', 'referenceLine': 'inputs.referenceLine', 'plane': 'inputs.referencePlane', 'angle': 'inputs.angle', 'length': 'inputs.length'},
    'circleProfile': {'center': 'inputs.centerPoint', 'plane': 'inputs.plane', 'radius': 'inputs.radius'},
    'createClosedProfile': {'curves': 'inputs.boundaryCurves'},
    'groupGeometry': {'members': 'inputs.members'},
    'loftSurface': {'profiles': 'inputs.profiles'},
    'createSpline': {name: 'inputs.' + name for name in ('points', 'startTangencyPlane', 'endTangencyPlane',
        'startTangencyStrength', 'endTangencyStrength', 'startTangentX', 'startTangentY', 'startTangentZ',
        'endTangentX', 'endTangentY', 'endTangentZ', 'splineType', 'closed')},
}


def validate_intrinsic_arguments(operation, arguments, signature):
    from mt_descriptor import Parser
    expected = INTRINSIC_ARGUMENTS.get(operation)
    if expected is None or not arguments: return
    if operation == 'loftSurface': arguments = {key: value for key, value in arguments.items() if key not in {'ruled', 'solid'}}
    sources = {row['source']: row['name'] for row in signature['value_inputs'] if row.get('source')}
    def normalize(node):
        if isinstance(node, list): return [normalize(item) for item in node]
        if not isinstance(node, dict): return node
        if node.get('kind') == 'ref' and '.'.join(node['path']) in sources:
            return {'kind': 'ref', 'path': ['inputs', sources['.'.join(node['path'])]]}
        return {key: normalize(value) for key, value in node.items()}
    wanted = {key: Parser(value).expression() for key, value in expected.items()}
    if normalize(arguments) != wanted:
        raise ValueError('Primitive arguments must follow the intrinsic port contract; put modelling expressions on module inputs')


def runtime_support(operation):
    if operation in {'solidBounds','booleanIntersectionParts','booleanDifferenceParts'}:
        return {'status':'backend_required','detail':'Native bounds and all-piece Boolean results; empty volume returns an empty solid list'}
    if operation in {'interpolatingSpline','curvePoint','transformSpline','trimSpline','nativeSectionLoft','placeSolidInFrame'}:
        return {'status':'backend_required','detail':'Native curve/loft/rigid-frame operation over explicitly supplied MT geometry; no aircraft-specific laws'}
    if operation in {'bezierCurve', 'bezierSurface', 'sweepSection', 'booleanUnion', 'booleanIntersection', 'scaleSolid'}:
        return {'status': 'backend_required', 'detail': 'Open CASCADE construction from explicitly supplied control points, path/profile or native solids; no class-specific modelling rules'}
    if operation == 'booleanDifference':
        return {'status': 'backend_required', 'detail': 'Open CASCADE solid subtraction with one valid closed solid result'}
    if operation == 'clipSolidByPlane':
        return {'status':'backend_required','detail':'Open CASCADE exact solid / directed plane half-space intersection; exactly one connected positive-volume solid required'}
    if operation == 'placeSolidInXY':
        return {'status': 'backend_required', 'detail': 'Open CASCADE rigid placement of a native solid by an XY heading and world-space origin'}
    if operation in {'closedSurfaceSolid','planarSplineFace'}:
        return {'status':'backend_required','detail':'Open CASCADE ordered planar spline caps / one connected sewn closed shell with valid positive volume; native face topology required'}
    if operation == 'ruledSplineSurface':
        return {'status':'backend_required','detail':'Open CASCADE ruled face between two native SplineCurves (cubic splines or circular arcs); open surface only'}
    if operation == 'arcCurve':
        return {'status':'backend_required','detail':'Open CASCADE exact circular arc about a centre in a plane, between two angles; same 0 deg rule as CircleProfile'}
    if operation == 'thickenSurface':
        return {'status':'backend_required','detail':'Open CASCADE offset with thickening of one connected sheet of native faces, towards a point; exactly one valid solid'}
    if operation in {'planarSurface','bilinearSurface','surfacePointNormal','interpolatedCurve'}:
        return {'status':'backend_required','detail':'Open CASCADE native polygon face / bilinear patch / normalized UV derivative sampling / ordered interpolation'}
    if operation in {'polyline','sphere','cylinder'}:
        return {'status':'backend_required','detail':'Open CASCADE ordered polyline / closed sphere / flat-capped straight cylinder; placement and ordering supplied by MT'}
    if operation in {'closedPolygonProfile','extrudeClosedProfile'}:
        return {'status':'backend_required','detail':'Open CASCADE planar straight-edge polygon / closed normal extrusion; 3..128 vertices'}
    if operation in {'collectionMap', 'collectionCount'}:
        return {'status': 'composition', 'detail': 'Generic collection component; typed specialization from the caller MT bindings'}
    if operation == 'loftSurface':
        return {'status': 'backend_required', 'detail': 'Open CASCADE circular-profile loft; bounded 2..64 sections'}
    if operation in {'compositePointLine', 'mtCompute'}:
        return {'status': 'composition', 'detail': 'MT body; support depends on expressions and called methods'}
    if operation in SUPPORTED:
        return {'status': 'supported', 'detail': 'Existing point/line/plane/value evaluator'}
    if operation in PARTIAL:
        return {'status': 'partial', 'detail': {'createSpline': 'Native typed two-endpoint Hermite spline with tangent vectors/strengths; legacy recipe preview remains sampled. Multi-point/closed/plane modes unsupported',
            'createClosedProfile': 'Represented connected boundaries only; no planar face kernel',
            'circleProfile': 'Resolved analytic circle/preview; native wire construction at loft boundary'}[operation]}
    return {'status': 'definition_only', 'detail': 'No executable preview/kernel implementation'}
