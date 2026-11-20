"""Generic native curve fitting, evaluation, transformations and section lofting.

Point generation, profile selection, section layout and aircraft rules are MT-owned.
"""
import math
from geometry_extrusion import backend
from geometry_control_net import points
from geometry_splines import curve_geometry, native_curve


def curve_record(curve):
    from OCP.Geom import Geom_BezierCurve, Geom_BSplineCurve
    from OCP.GeomConvert import GeomConvert
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from importlib.metadata import version
    if not isinstance(curve, (Geom_BezierCurve, Geom_BSplineCurve)):
        curve=GeomConvert.CurveToBSplineCurve_s(curve)
    poles=[[curve.Pole(i).X(),curve.Pole(i).Y(),curve.Pole(i).Z()] for i in range(1,curve.NbPoles()+1)]
    if isinstance(curve,Geom_BezierCurve) and curve.Degree()==3:
        spec={'kind':'cubic Bezier','poles':poles}
    else:
        if not isinstance(curve,Geom_BSplineCurve): curve=GeomConvert.CurveToBSplineCurve_s(curve)
        poles=[[curve.Pole(i).X(),curve.Pole(i).Y(),curve.Pole(i).Z()] for i in range(1,curve.NbPoles()+1)]
        spec={'kind':'B-spline','poles':poles,'degree':curve.Degree(),
              'knots':[curve.Knot(i) for i in range(1,curve.NbKnots()+1)],
              'multiplicities':[curve.Multiplicity(i) for i in range(1,curve.NbKnots()+1)],
              'weights':[curve.Weight(i) for i in range(1,curve.NbPoles()+1)]}
    edge=BRepBuilderAPI_MakeEdge(curve).Edge()
    if not BRepCheck_Analyzer(edge).IsValid():raise ValueError('Native curve is invalid')
    props=GProp_GProps();BRepGProp.LinearProperties_s(edge,props)
    a,b=curve.FirstParameter(),curve.LastParameter()
    samples=[]
    for i in range(65):
        p=curve.Value(a+(b-a)*i/64);samples.append([p.X(),p.Y(),p.Z()])
    return {'status':'valid','valid':True,'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'kind':'native spline','degree':curve.Degree(),'segment_count':1 if isinstance(curve,Geom_BezierCurve) else curve.NbKnots()-1,
            'length':props.Mass(),'spline_spec':spec,
            'controlPoints':[{'coordinates':p} for p in poles],
            'points':[{'coordinates':samples[0]},{'coordinates':samples[-1]}],'samples':samples}


def interpolate_spline(points):
    backend()
    from OCP.TColgp import TColgp_HArray1OfPnt
    from OCP.gp import gp_Pnt
    from OCP.GeomAPI import GeomAPI_Interpolate
    from geometry_control_net import points as checked_points
    coordinates=checked_points(points,2,128)
    if any(math.dist(a,b)<1e-9 for a,b in zip(coordinates,coordinates[1:])):
        raise ValueError('InterpolatingSpline requires distinct consecutive points')
    data=TColgp_HArray1OfPnt(1,len(coordinates))
    for i,p in enumerate(coordinates,1):data.SetValue(i,gp_Pnt(*p))
    fit=GeomAPI_Interpolate(data,False,1e-8);fit.Perform()
    if not fit.IsDone():raise ValueError('Native spline interpolation failed')
    return curve_record(fit.Curve())


def curve_point(curve,parameter):
    if not math.isfinite(parameter) or not 0<=parameter<=1:raise ValueError('CurvePoint parameter must be in [0, 1]')
    geometry=curve_geometry(native_curve(curve,'CurvePoint requires a native curve'))
    p=geometry.Value(geometry.FirstParameter()+parameter*(geometry.LastParameter()-geometry.FirstParameter()))
    return {'coordinates':[p.X(),p.Y(),p.Z()]}


def transform_spline(curve,factors,origin):
    from OCP.Geom import Geom_BezierCurve
    from OCP.GeomConvert import GeomConvert
    if len(factors)!=3 or any(not math.isfinite(v) or v<=0 for v in factors):raise ValueError('Spline scale factors must be positive')
    offset=points([origin],1,1)[0]
    geometry=curve_geometry(native_curve(curve,'TransformSpline requires a native curve'))
    if not isinstance(geometry,Geom_BezierCurve):geometry=GeomConvert.CurveToBSplineCurve_s(geometry)
    geometry=geometry.Copy()
    from OCP.gp import gp_Pnt
    for i in range(1,geometry.NbPoles()+1):
        p=geometry.Pole(i);xyz=[p.X(),p.Y(),p.Z()]
        geometry.SetPole(i,gp_Pnt(*(xyz[k]*factors[k]+offset[k] for k in range(3))))
    return curve_record(geometry)


def trim_spline(curve,start,end):
    if not 0<=start<end<=1:raise ValueError('TrimSpline requires 0 <= start < end <= 1')
    from OCP.Geom import Geom_TrimmedCurve
    geometry=curve_geometry(native_curve(curve,'TrimSpline requires a native curve'))
    a,b=geometry.FirstParameter(),geometry.LastParameter()
    return curve_record(Geom_TrimmedCurve(geometry,a+start*(b-a),a+end*(b-a)))


def loft_sections(sections,reversed,maxDegree,tolerance):
    backend()
    if not 2<=len(sections)<=32 or not 2<=maxDegree<=8 or not 1e-9<=tolerance<=1e-4:
        raise ValueError('NativeSectionLoft requires 2..32 sections, degree 2..8 and a bounded tolerance')
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge,BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.GeomAbs import GeomAbs_C1
    from geometry_mesh import single_solid,solid_mesh
    loft=BRepOffsetAPI_ThruSections(True,False,tolerance);loft.SetMaxDegree(maxDegree);loft.SetContinuity(GeomAbs_C1);loft.CheckCompatibility(True)
    for row in sections:
        if len(row)!=len(reversed):raise ValueError('Loft sections must match the explicit boundary orientation list')
        wire=BRepBuilderAPI_MakeWire()
        for value,reverse in zip(row,reversed):
            edge=BRepBuilderAPI_MakeEdge(curve_geometry(native_curve(value,'Loft requires native spline boundaries'))).Edge()
            if reverse:edge.Reverse()
            wire.Add(edge)
        if not wire.IsDone():raise ValueError('Loft boundary edges do not join')
        loft.AddWire(wire.Wire())
    loft.Build()
    if not loft.IsDone():raise ValueError('Native section loft failed')
    return solid_mesh(single_solid(loft.Shape(),'NativeSectionLoft'))


def place_solid_in_frame(solid,origin,axes):
    from OCP.gp import gp_Trsf
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from geometry_mesh import read_native_solid,single_solid,solid_mesh
    if len(axes)!=3 or any(len(row)!=3 for row in axes):raise ValueError('A frame needs three orthonormal axes')
    if any(not math.isfinite(v) for row in axes for v in row):raise ValueError('Frame axes must be finite')
    for i in range(3):
        for j in range(3):
            if abs(sum(axes[i][k]*axes[j][k] for k in range(3))-(1 if i==j else 0))>1e-8:
                raise ValueError('Frame axes must be orthonormal')
    cross=[axes[0][1]*axes[1][2]-axes[0][2]*axes[1][1],axes[0][2]*axes[1][0]-axes[0][0]*axes[1][2],axes[0][0]*axes[1][1]-axes[0][1]*axes[1][0]]
    if sum(cross[k]*axes[2][k] for k in range(3))<1-1e-8:raise ValueError('Frame must be right handed')
    p=points([origin],1,1)[0];transform=gp_Trsf()
    transform.SetValues(*(v for row in range(3) for v in [axes[0][row],axes[1][row],axes[2][row],p[row]]))
    return solid_mesh(single_solid(BRepBuilderAPI_Transform(read_native_solid(solid,'PlaceSolidInFrame'),transform,True).Shape(),'PlaceSolidInFrame'))
