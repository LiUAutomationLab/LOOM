MT SurfaceFiller {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Fills a hole: a plate surface (Open CASCADE GeomPlate) across the open boundary of the surface nearest the point near, tangent (G1) to the surface around it, optionally through extra points. The result is the patch; sew it on with SewSurfaces or StitchSurfaces. Instead of a hole of a surface, curves fills across free boundary curves that close one loop (sketch curves, body edges through EdgeChainCurve): where a curve runs along an open edge of surface (if given) the patch meets it with the continuity, elsewhere it only passes through the curve. To make a solid of a closed set of surfaces, stitch them with StitchSurfaces."; useWhen "Use it to fill a hole bounded by curved edges, unlike FillSurface which handles straight edges."; }
  methodSignature {
    value Surface surface source configuration.surface optional;
    value Point near source configuration.near optional;
    value String continuity source configuration.continuity;
    value List<Point> through source configuration.through;
    value List<Curve> curves source configuration.curves;
    output Surface surface;
  }
  configuration {
    parameter Surface surface optional;
    parameter Point near optional;
    parameter String continuity domain ["C0", "G1", "G2"] default "G1";
    parameter List<Point> through default [];
    parameter List<Curve> curves default [];
  }
  algorithm {
    operation surfaceFiller;
  }
}
