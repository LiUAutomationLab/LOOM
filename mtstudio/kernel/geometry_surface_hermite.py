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
        self.side = None
        self.first, self.last = self.curve.FirstParameter(), self.curve.LastParameter()
        self.closed = self.curve.Value(self.first).Distance(self.curve.Value(self.last)) < 1e-8

    def point(self, s):
        return np.array(self.curve.Value(self.first + s * (self.last - self.first)).Coord())

    def _outward(self):
        """Which way off the edge leaves its face: +1 along tangent x normal, -1 against it. The face lies on one side all along its edge, so it is asked in the middle, where the probe
        cannot meet the next boundary; asked at every place, it turned round at one of a hundred and the surface could not be fitted (2026-12-17)."""
        if self.side is None:
            votes = 0
            for share in (.31, .5, .67):
                p, tangent = gp_Pnt(), gp_Vec()
                self.curve.D1(self.first + share * (self.last - self.first), p, tangent)
                uv = np.array(GeomAPI_ProjectPointOnSurf(p, self.surface).LowerDistanceParameters())
                columns = np.array([self.surface.DN(*uv, 1, 0).Coord(), self.surface.DN(*uv, 0, 1).Coord()]).T
                cross = np.cross(tangent.Coord(), np.cross(columns[:, 0], columns[:, 1]))
                step = np.linalg.lstsq(columns, cross / np.linalg.norm(cross), rcond=None)[0] * max(1e-8, 1e-3 * self.curve.Value(self.first).Distance(p))
                inside = [BRepClass_FaceClassifier(self.face, gp_Pnt2d(*(uv + way * step)), 1e-10).State() == TopAbs_IN for way in (1, -1)]
                votes += inside[1] - inside[0]
            self.side = 1 if votes >= 0 else -1
        return self.side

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
        direction *= self._outward()
        a, b = direction * gap * bulge
        for k in range(1, order + 1):
            jets.append(sum(math.comb(k, j) * a**j * b**(k-j) * np.array(surface.DN(*uv, j, k-j).Coord()) for j in range(k + 1)))
        return jets


def _end_poles(jets, degree):
    # Invert the endpoint forward-difference formula for a Bezier polynomial.
    return [sum(math.comb(i, j) * math.factorial(degree-j) / math.factorial(degree) * jets[j] for j in range(i+1)) for i in range(len(jets))]


def strip(rows, degree, periodic=False, tolerance=1e-7, across=None):
    """Interpolate cross-section control polygons on one common longitudinal B-spline basis. `across`: the (knots, multiplicities) of the cross-section
    spline the rows are the poles of (a single Bezier span of `degree` without it)."""
    cross_knots, cross_mults = across or ([0.,1.],[degree+1,degree+1])
    width = sum(cross_mults)-degree-1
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
        grid = Grid(1, n, 1, width)
        for i, section in enumerate(controls, 1):
            for j, point in enumerate(section, 1):
                grid.SetValue(i, j, gp_Pnt(*point))
        surface = Geom_BSplineSurface(grid, uk, _array(Real,cross_knots), um, _array(Integer,cross_mults), order, degree, periodic, False)
        # Test every interpolated column between its interpolation sites. This also
        # checks the derivative-carrying control rows, not just the two positions.
        checks = (samples + np.r_[samples[1:],1.])/2
        mids = np.array([rows(float(s)) for s in checks])
        error = 0.
        for j in range(width):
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


def through_sections(edges, start=None, end=None, order_start=0, order_end=0):
    """A loft through open section edges, exact on each of them, and tangent (1), curvature (2) or G3 (3) to the face `start` along the first and `end` along
    the last: across the sections one spline each, whose first derivatives at the ends are the neighbour's own."""
    supports = [EdgeSupport(edge) for edge in edges]
    if order_start:
        supports[0] = EdgeSupport(edges[0], start)
    if order_end:
        supports[-1] = EdgeSupport(edges[-1], end)
    ways, flip = [False], False      # every section run the same way as the first
    for a,b in zip(supports,supports[1:]):
        near = lambda turned: sum(np.linalg.norm(a.point(1-s if flip else s)-b.point(1-s if turned else s)) for s in (0.,.5,1.))
        flip = near(True) < near(False)
        ways.append(flip)
    at = lambda i,s: supports[i].point(1-s if ways[i] else s)
    steps = [np.mean([np.linalg.norm(at(i,s)-at(i+1,s)) for s in np.linspace(0,1,9)]) for i in range(len(edges)-1)]
    if min(steps) < 1e-9:
        raise ValueError('Two sections next to each other are the same curve')
    places = np.r_[0.,np.cumsum(steps)/sum(steps)]
    sites = np.r_[[0.]*(order_start+1),places[1:-1],[1.]*(order_end+1)]
    count = len(sites)
    degree = min(5,count-1)
    inner = [float(np.mean(sites[i+1:i+1+degree])) for i in range(count-degree-1)]
    knots, mults = [0.], [degree+1]
    for value in inner:
        if value-knots[-1] < 1e-9:
            mults[-1] += 1
        else:
            knots.append(value); mults.append(1)
    knots.append(1.); mults.append(degree+1)

    Real, Integer, Points, _ = arrays()
    uk, um = _array(Real,knots), _array(Integer,mults)
    columns = [Geom_BSplineCurve(_array(Points,[gp_Pnt(float(i==k),0,0) for i in range(count)]),uk,um,degree,False) for k in range(count)]
    value = lambda site,k: [curve.DN(site,k).X() if k else curve.Value(site).X() for curve in columns]
    matrix = np.array([value(0.,k) for k in range(order_start+1)]+[value(float(p),0) for p in places[1:-1]]+[value(1.,k) for k in range(order_end+1)])
    solve = np.linalg.inv(matrix)

    def section(s):
        points = [at(i,s) for i in range(len(edges))]
        first = supports[0].jet(1-s if ways[0] else s,points[1],order_start,1/(places[1]-places[0]))
        last = supports[-1].jet(1-s if ways[-1] else s,points[-2],order_end,1/(places[-1]-places[-2]))
        goals = first+points[1:-1]+[(-1)**k*jet for k,jet in enumerate(last)]
        return list(solve@np.array(goals))
    return strip(section,degree,across=(knots,mults))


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
    from OCP.BRepTools import BRepTools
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
        return _trimmed(surface, seed)
    raise ValueError('The boundary supports and interior points cannot be matched to the selected derivative order within tolerance.')


def _trimmed(surface, seed):
    """A surface over the same parameters as the seed's, cut by the seed's own boundary there."""
    from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeEdge
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.occ_compat import occ_edge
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
    BRepLib.SameParameter_s(face,1e-7,True)      # else the curve and the surface disagree by a hair more than the edge admits, and the face is invalid
    return face


def fair_patch(seed, boundaries, through=(), corner=0.):
    """One trimmed patch through its boundary, tangent (1), curvature continuous (2) or G3 and G4 to the neighbour along each edge that has one, through the given
    points, and as even inside as those allow (the least change of curvature). Along an edge only what the contact needs is held - the tangent plane, for 2
    the curvature across, and so on - so neighbours that disagree a little do not make the inside swing. `corner` leaves that share of each edge free at both ends."""
    from OCP.BRepTools import BRepTools
    geom = BRep_Tool.Surface_s(seed)
    u0,u1,v0,v1 = BRepTools.UVBounds_s(seed)
    origin, scale = np.array([u0,v0]), np.array([u1-u0,v1-v0])
    if min(scale) < 1e-12:
        raise ValueError('The seed surface has a collapsed parameter range.')

    def uv_of(surface, point):
        return np.array(GeomAPI_ProjectPointOnSurf(gp_Pnt(*point),surface).LowerDistanceParameters())

    def jacobian(uv):
        return np.array([geom.DN(*uv,1,0).Coord(),geom.DN(*uv,0,1).Coord()]).T * scale

    # (place, direction, derivative order, goal, None or the normal it is measured along, the size an error is compared with)
    def conditions(count):
        out = []
        for edge, face, order in boundaries:
            support = EdgeSupport(edge, face)
            for fraction in np.linspace(0,1,count):
                t = support.first+(support.last-support.first)*fraction
                pt, tangent = gp_Pnt(),gp_Vec()
                support.curve.D1(t,pt,tangent)
                point = np.array(pt.Coord())
                uv = uv_of(geom,point)
                place = (uv-origin)/scale
                out.append((place,(0,0),0,point,None,1e-6))
                if not order or fraction in (0,1) or not corner <= fraction <= 1-corner:
                    continue
                jac = jacobian(uv)
                along = np.linalg.lstsq(jac,np.array(tangent.Coord()),rcond=None)[0]
                across = np.array([-along[1],along[0]])/np.linalg.norm(along)
                near = uv_of(support.surface,point)
                d = lambda i,j: np.array(support.surface.DN(*near,i,j).Coord())
                theirs = np.column_stack((d(1,0),d(0,1)))
                normal = np.cross(theirs[:,0],theirs[:,1])
                size = np.linalg.norm(normal)
                if size < 1e-16:
                    continue
                normal /= size
                a,b = np.linalg.lstsq(theirs,jac@across,rcond=None)[0]
                step = theirs@[a,b]
                reach = np.linalg.norm(step)
                for k in range(1,order+1):      # the last one only along the normal: that is all the contact needs
                    goal = sum(math.comb(k,j)*a**j*b**(k-j)*d(j,k-j) for j in range(k+1))
                    size = reach*2e-3 if k == 1 else max(.02*np.linalg.norm(goal),reach**k*2e-2/max(span,1e-9)**(k-1))
                    out.append((place,across,k,goal,normal if k == order else None,size))
        for p in through:
            out.append(((uv_of(geom,p)-origin)/scale,(0,0),0,np.array(p),None,1e-6))
        return out

    def equations(n, rows_):
        rows, goals = [], []
        for (u,v),(a,b),k,goal,normal,size in rows_:
            row = sum(math.comb(k,j)*a**j*b**(k-j)*np.outer(_basis(n,u,j),_basis(n,v,k-j)) for j in range(k+1)).ravel() / size
            if normal is None:
                rows.extend(np.kron(row[None,:],np.eye(3)))
                goals.extend(np.asarray(goal)/size)
            else:
                rows.append(np.outer(row,normal).ravel())
                goals.append(np.dot(normal,goal)/size)
        return np.array(rows),np.array(goals)

    middle = np.linalg.norm(jacobian(origin+scale/2),axis=0)
    span = float(np.sqrt(middle[0]*middle[1]))

    def evenness(n):
        rows = []
        for u in np.linspace(0,1,n+3):
            for v in np.linspace(0,1,n+3):
                for order, share in ((3,1.),(2,.05)):
                    for j in range(order+1):
                        size = (span/middle[0])**j*(span/middle[1])**(order-j)*math.sqrt(math.comb(order,j))*share/(n+3)
                        rows.append(np.outer(_basis(n,u,j),_basis(n,v,order-j)).ravel()*size/span)
        return np.kron(np.array(rows),np.eye(3))

    Real,Integer,_,Grid = arrays()
    tests = conditions(41)
    kept = None
    for n in (8,11,14):
        held,goals = equations(n,conditions(2*n+1))
        smooth = evenness(n)
        check,wanted = equations(n,tests)
        for weight in (1e-1,1e-3,1e-5):
            xyz = np.linalg.lstsq(np.vstack((held,smooth*weight)),np.r_[goals,np.zeros(len(smooth))],rcond=1e-14)[0]
            miss = float(np.max(np.abs(check@xyz-wanted)))
            if kept is None or miss < .5*kept[0]:      # a rougher inside has to buy a clearly better joint
                kept = (miss,n,xyz)
            if miss <= 1:
                break
        if kept[0] <= 1:
            break
    miss,n,xyz = kept
    if miss > 60:
        raise ValueError('The neighbours along the boundary ask for directions one patch cannot follow: split the opening, or ask for less continuity.')
    grid = Grid(1,n+1,1,n+1)
    for i,row in enumerate(xyz.reshape(n+1,n+1,3),1):
        for j,p in enumerate(row,1):
            grid.SetValue(i,j,gp_Pnt(*p))
    mult = _array(Integer,[n+1,n+1])
    return _trimmed(Geom_BSplineSurface(grid,_array(Real,[u0,u1]),_array(Real,[v0,v1]),mult,mult,n,n),seed)


def match_patch(seed, targets, order=3):
    from mtstudio.kernel.geometry_surface_recipes import distance,edges_of,vertex
    constraints = [(edge,face,order) for edge,face in targets]
    for edge in edges_of(seed):
        curve = EdgeSupport(edge)
        # The two connecting edges are free to bend into the support. Holding their
        # original curvature all the way to the shared vertex can contradict G3.
        if any(distance(vertex(curve.point(s).tolist()),target)<2e-5 for s in (0.,1.) for target,_ in targets):
            continue
        constraints.append((edge,None,0))
    from mtstudio.kernel.geometry_surface_joints import best
    return best([*([lambda: constrained_patch(seed,constraints)] if order > 2 else []),lambda: fair_patch(seed,constraints)],constraints)


def match_quad(face, selected, targets, order_at=3):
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
            b = edge.jet(u,a[0],order_at,1.)
            return _end_poles(a,3+order_at)+_end_poles(b,3+order_at)[::-1]
        faces.append(strip(section,3+order_at))
    return faces[0] if len(faces)==1 else sewn(faces,1e-6)
