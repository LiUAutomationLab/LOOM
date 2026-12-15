MT SurfaceFiller {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Fills a hole: a plate surface (Open CASCADE GeomPlate) across the open boundary of the surface nearest the point near, tangent (G1) to the surface around it, optionally through extra points. The result is the patch; sew it on with SewSurfaces or StitchSurfaces. Instead of a hole of a surface, curves fills across free boundary curves that close one loop (sketch curves, body edges through EdgeChainCurve): where a curve runs along an open edge of surface (if given) the patch meets it with the continuity, elsewhere it only passes through the curve. To make a solid of a closed set of surfaces, stitch them with StitchSurfaces."; useWhen "Use it to fill a hole bounded by curved edges, unlike FillSurface which handles straight edges."; }
  outputs {
    value Surface surface source parameters.surface optional;
    value Point near source parameters.near optional;
    value String continuity source parameters.continuity;
    value List<Point> through source parameters.through;
    value List<Curve> curves source parameters.curves;
    output Surface surface;
  }
  parameters {
    parameter Surface surface optional;
    parameter Point near optional;
    parameter String continuity domain ["C0", "G1", "G2"] default "G1";
    parameter List<Point> through default [];
    parameter List<Curve> curves default [];
  }
  steps {
    operation surfaceFiller;
  }
}
