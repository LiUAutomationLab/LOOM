"""Tensor-product strips with independently constrained derivatives on their two boundaries."""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.Geom import Geom_BSplineCurve, Geom_BSplineSurface
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Pnt, gp_Pnt2d, gp_Vec

from mtstudio.kernel.geometry_surface_recipes import arrays


def _array(cls, values):
    result = cls(1, len(values))
    for i, v in enumerate(values, 1):
        result.SetValue(i, v)
    return result


class EdgeSupport:
    def __init__(self, edge, face=None):
        self.curve = BRepAdaptor_Curve(edge)
        self.face = face
        self.surface = BRep_Tool.Surface_s(face) if face is not None else None
        self.first, self.last = self.curve.FirstParameter(), self.curve.LastParameter()
        self.closed = self.curve.Value(self.first).Distance(self.curve.Value(self.last)) < 1e-8

    def point(self, s):
        return np.array(self.curve.Value(self.first + s * (self.last - self.first)).Coord())

    def jet(self, s, other, order, bulge):
        t = self.first + s * (self.last - self.first)
        p, tangent = gp_Pnt(), gp_Vec()
        self.curve.D1(t, p, tangent)
        position = np.array(p.Coord())
        jets = [position]
        if not order:
            return jets
        surface = self.surface
        uv = np.array(GeomAPI_ProjectPointOnSurf(p, surface).LowerDistanceParameters())
        columns = np.array([surface.DN(*uv, 1, 0).Coord(), surface.DN(*uv, 0, 1).Coord()]).T
        cross = np.cross(tangent.Coord(), np.cross(columns[:, 0], columns[:, 1]))
        norm = np.linalg.norm(cross)
        if norm < 1e-16:
            raise ValueError('A support edge has a singular tangent plane.')
        gap = np.linalg.norm(position - other)
        if gap < 1e-9:
            raise ValueError('The selected edges touch. Select two separated edges.')
        direction = np.linalg.lstsq(columns, cross / norm, rcond=None)[0]
        # At a corner the inward probe can land exactly on the next boundary.
        # Use the one-sided orientation of this edge for its endpoint derivatives.
        inside_s = min(.999, max(.001, s))
        anchor = uv if inside_s == s else np.array(GeomAPI_ProjectPointOnSurf(gp_Pnt(*self.point(inside_s)),surface).LowerDistanceParameters())
        probe = anchor + direction * max(1e-8, 1e-4 * gap)
        if BRepClass_FaceClassifier(self.face, gp_Pnt2d(*probe), 1e-10).State() == TopAbs_IN:
            direction *= -1
        a, b = direction * gap * bulge
        for k in range(1, order + 1):
            jets.append(sum(math.comb(k, j) * a**j * b**(k-j) * np.array(surface.DN(*uv, j, k-j).Coord()) for j in range(k + 1)))
        return jets


def _end_poles(jets, degree):
    # Invert the endpoint forward-difference formula for a Bezier polynomial.
    return [sum(math.comb(i, j) * math.factorial(degree-j) / math.factorial(degree) * jets[j] for j in range(i+1)) for i in range(len(jets))]


def strip(rows, degree, periodic=False, tolerance=1e-7):
    """Interpolate cross-section control polygons on one common longitudinal B-spline basis."""
    Real, Integer, Points, Grid = arrays()
    order = 5
    for n in (13, 25, 49, 97):
        intervals = n if periodic else n-order
        knots = np.linspace(0, 1, intervals+1)
        mult = [1]*len(knots)
        if not periodic:
            mult[0] = mult[-1] = order+1
        uk, um = _array(Real, knots), _array(Integer, mult)
        expanded = np.repeat(knots, mult)
        samples = np.arange(n)/n if periodic else np.array([np.mean(expanded[i+1:i+1+order]) for i in range(n)])
        def basis(column):
            poles = _array(Points, [gp_Pnt(float(i == column), 0, 0) for i in range(n)])
            curve = Geom_BSplineCurve(poles, uk, um, order, periodic)
            return [curve.Value(s).X() for s in samples]
        matrix = np.array([basis(i) for i in range(n)]).T
        data = np.array([rows(float(s)) for s in samples])
        controls = np.linalg.solve(matrix, data.reshape(n,-1)).reshape(data.shape)
        grid = Grid(1, n, 1, degree+1)
        for i, section in enumerate(controls, 1):
            for j, point in enumerate(section, 1):
                grid.SetValue(i, j, gp_Pnt(*point))
        surface = Geom_BSplineSurface(grid, uk, _array(Real,[0.,1.]), um, _array(Integer,[degree+1,degree+1]), order, degree, periodic, False)
        # Test every interpolated column between its interpolation sites. This also
        # checks the derivative-carrying control rows, not just the two positions.
        checks = (samples + np.r_[samples[1:],1.])/2
        mids = np.array([rows(float(s)) for s in checks])
        error = 0.
        for j in range(degree+1):
            curve = Geom_BSplineCurve(_array(Points,[gp_Pnt(*v) for v in controls[:,j]]),uk,um,order,periodic)
            error = max(error, max(np.linalg.norm(np.array(curve.Value(s).Coord())-p) for s,p in zip(checks,mids[:,j])))
        if error <= tolerance:
            return BRepBuilderAPI_MakeFace(surface,tolerance).Face()
    raise ValueError('The boundary varies too sharply to meet the requested continuity tolerance.')


def between(a, b, order_a, order_b, bulge=1., align='auto', seam=0.):
    if a.closed != b.closed:
        raise ValueError('Choose two open edges or two closed edges.')
    if seam and not a.closed:
        raise ValueError('A seam offset requires two closed edges.')
    def parameter(s, reverse):
        t = 1-s if reverse else s
        return (t+seam)%1 if a.closed else t
    def cost(reverse):
        return sum(np.linalg.norm(a.point(s) - b.point(parameter(s,reverse))) for s in (0.,.25,.5,.75,1.))
    reverse = align == 'reverse' or (align == 'auto' and cost(True)<cost(False))
    degree = order_a + order_b + 1
    def section(s):
        t = parameter(s, reverse)
        ja = a.jet(s,b.point(t),order_a,bulge)
        jb = b.jet(t,ja[0],order_b,bulge)
        return _end_poles(ja,degree) + _end_poles(jb,degree)[::-1]
    return strip(section,degree,a.closed)


def _basis(n, t, order):
    """Bernstein basis derivatives with respect to a unit parameter."""
    m = n-order
    basis = np.array([math.comb(m,i)*t**i*(1-t)**(m-i) for i in range(m+1)])
    result = np.zeros(n+1)
    for j in range(order+1):
        result[j:j+m+1] += (-1)**(order-j)*math.comb(order,j)*basis
    return result * (math.factorial(n)//math.factorial(m))


def constrained_patch(seed, boundaries, through=()):
    """Fit one trimmed patch. Hard constraints on transverse jets give geometric
    contact along each edge; interior samples choose among the admissible shapes."""
    from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeEdge
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.occ_compat import occ_edge
    geom = BRep_Tool.Surface_s(seed)
    u0,u1,v0,v1 = BRepTools.UVBounds_s(seed)
    origin = np.array([u0,v0]); scale = np.array([u1-u0,v1-v0])
    if min(scale) < 1e-12:
        raise ValueError('The seed surface has a collapsed parameter range.')

    def uv_of(surface, point):
        return np.array(GeomAPI_ProjectPointOnSurf(gp_Pnt(*point),surface).LowerDistanceParameters())

    def conditions(count):
        constraints = []
        for edge, face, order in boundaries:
            support = EdgeSupport(edge, face)
            surf = support.surface
            for fraction in np.linspace(0,1,count):
                t = support.first+(support.last-support.first)*fraction
                pt, tangent = gp_Pnt(),gp_Vec()
                support.curve.D1(t,pt,tangent)
                point = np.array(pt.Coord())
                uv = uv_of(geom,point)
                normalized = (uv-origin)/scale
                constraints.append((normalized,(0,0),0,point,None))
                if not order or fraction in (0,1):
                    continue
                jac = np.array([geom.DN(*uv,1,0).Coord(),geom.DN(*uv,0,1).Coord()]).T * scale
                along = np.linalg.lstsq(jac,tangent.Coord(),rcond=None)[0]
                across = np.array([-along[1],along[0]])/np.linalg.norm(along)
                near = uv_of(surf,point)
                support_jac = np.array([surf.DN(*near,1,0).Coord(),surf.DN(*near,0,1).Coord()]).T
                a,b = np.linalg.lstsq(support_jac,jac@across,rcond=None)[0]
                from OCP.BRepAdaptor import BRepAdaptor_Surface
                from OCP.GeomAbs import GeomAbs_Plane
                normal = None
                if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane:
                    normal = np.cross(support_jac[:,0],support_jac[:,1])
                    normal /= np.linalg.norm(normal)
                for k in range(1,order+1):
                    derivative = sum(math.comb(k,j)*a**j*b**(k-j)*np.array(surf.DN(*near,j,k-j).Coord()) for j in range(k+1))
                    constraints.append((normalized,across,k,derivative,normal))
        for p in through:
            constraints.append(((uv_of(geom,p)-origin)/scale,(0,0),0,p,None))
        return constraints

    def equations(n, constraints):
        rows, goals = [], []
        for (u,v),(a,b),k,point,normal in constraints:
            row = sum(math.comb(k,j)*a**j*b**(k-j)*np.outer(_basis(n,u,j),_basis(n,v,k-j)) for j in range(k+1)).ravel()
            weight = 1/math.factorial(k)
            if normal is None:
                rows.extend(np.kron(row[None,:], np.eye(3))*weight)
                goals.extend(np.array(point)*weight)
            else:
                rows.append(np.outer(row,normal).ravel()*weight)
                goals.append(np.dot(normal,point)*weight)
        return np.array(rows),np.array(goals)

    def trim(surface):
        wire = BRepBuilderAPI_MakeWire()
        walk = BRepTools_WireExplorer(BRepTools.OuterWire_s(seed),seed)
        while walk.More():
            edge = walk.Current()
            curve = BRep_Tool.CurveOnSurface_s(edge,seed,0.,0.)
            first,last = BRep_Tool.Range_s(edge,seed)
            new = BRepBuilderAPI_MakeEdge(curve,surface,first,last).Edge()
            if edge.Orientation() == TopAbs_REVERSED:
                new = occ_edge(new.Reversed())
            wire.Add(new)
            walk.Next()
        face = BRepBuilderAPI_MakeFace(surface,wire.Wire(),True).Face()
        BRepLib.BuildCurves3d_s(face,1e-7)
        return face

    Real,Integer,_,Grid = arrays()
    tests = conditions(32)
    for n in (8,12,16):
        exact,targets = equations(n,conditions(2*n+1))
        interior = []
        for u in np.linspace(0,1,n+2):
            for v in np.linspace(0,1,n+2):
                interior.append(((u,v),(0,0),0,geom.Value(*(origin+scale*[u,v])).Coord(),None))
        soft,shape = equations(n,interior)
        # Fit the seed with a small relative weight so the boundary controls take precedence.
        matrix = np.vstack((exact,soft*1e-5))
        xyz = np.linalg.lstsq(matrix,np.r_[targets,shape*1e-5],rcond=1e-13)[0]
        validation,desired = equations(n,tests)
        if np.max(np.abs(validation@xyz-desired)) > 3e-6:
            continue
        grid = Grid(1,n+1,1,n+1)
        for i,row in enumerate(xyz.reshape(n+1,n+1,3),1):
            for j,p in enumerate(row,1):
                grid.SetValue(i,j,gp_Pnt(*p))
        mult = _array(Integer,[n+1,n+1])
        surface = Geom_BSplineSurface(grid,_array(Real,[u0,u1]),_array(Real,[v0,v1]),mult,mult,n,n)
        return trim(surface)
    raise ValueError('The boundary supports and interior points cannot be matched to the selected derivative order within tolerance.')


def match_patch(seed, targets):
    from mtstudio.kernel.geometry_surface_recipes import distance,edges_of,vertex
    constraints = [(edge,face,3) for edge,face in targets]
    for edge in edges_of(seed):
        curve = EdgeSupport(edge)
        # The two connecting edges are free to bend into the support. Holding their
        # original curvature all the way to the shared vertex can contradict G3.
        if any(distance(vertex(curve.point(s).tolist()),target)<2e-5 for s in (0.,1.) for target,_ in targets):
            continue
        constraints.append((edge,None,0))
    return constrained_patch(seed,constraints)


def match_quad(face, selected, targets):
    """A single strip per target edge. The opposite boundary and the first two
    transverse derivatives of the original surface there remain unchanged."""
    from mtstudio.kernel.geometry_surface_recipes import edges_of,sewn
    from mtstudio.kernel.geometry_surface_options_more import chained
    edges = edges_of(face)
    if len(edges) != 4:
        return None
    own = EdgeSupport(selected)
    ends = [own.point(s) for s in (0,1)]
    opposite = next((edge for edge in edges if all(np.linalg.norm(EdgeSupport(edge).point(s)-p)>1e-6 for s in (0,1) for p in ends)),None)
    if opposite is None:
        return None
    far = EdgeSupport(opposite,face)
    order, closed = chained([e for e,_ in targets])
    if closed:
        raise ValueError('Select an open chain across the matched side.')
    chain = [(EdgeSupport(e,next(f for other,f in targets if other.IsSame(e))),rev) for e,rev in order]
    start = chain[0][0].point(int(chain[0][1]))
    end = chain[-1][0].point(1-int(chain[-1][1]))
    reverse = np.linalg.norm(far.point(0)-end)+np.linalg.norm(far.point(1)-start) < np.linalg.norm(far.point(0)-start)+np.linalg.norm(far.point(1)-end)
    from OCP.GCPnts import GCPnts_AbscissaPoint
    lengths = [GCPnts_AbscissaPoint.Length_s(edge.curve) for edge,_ in chain]
    stations = np.r_[0.,np.cumsum(lengths)/sum(lengths)]
    faces = []
    for i,(edge,rev) in enumerate(chain):
        def section(s):
            t = stations[i] + s*(stations[i+1]-stations[i])
            t = 1-t if reverse else t
            u = 1-s if rev else s
            a = far.jet(t,edge.point(u),2,-1.)
            b = edge.jet(u,a[0],3,1.)
            return _end_poles(a,6)+_end_poles(b,6)[::-1]
        faces.append(strip(section,6))
    return faces[0] if len(faces)==1 else sewn(faces,1e-6)
