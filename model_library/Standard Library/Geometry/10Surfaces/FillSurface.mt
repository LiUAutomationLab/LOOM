MT FillSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Fills a closed boundary of straight edges with a smooth surface (Open CASCADE filling). boundary is the corner points in order, closed back to the first; the points need not lie in one plane. through is an optional list of points the surface is pulled through, so a dome or a dish can be shaped inside a flat-looking frame. Instead of boundary points (straight edges between them), curves gives the boundary as curves that meet end to end in a loop (splines, arcs, sketch paths, body edges through EdgeChainCurve); with curves, adjacent surfaces and continuities (C0, G1 or G2, one per curve) make the patch tangent or curvature continuous to the surfaces beside it, edge by edge, as BoundarySurface. crown raises the middle of the patch along its normal by that height."; useWhen "Use it to fill a closed boundary of straight edges with a smooth surface."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter List<Point> boundary default [];
    parameter List<Point> through default [];
    parameter List<Curve> curves default [];
    parameter List<Surface> adjacent default [];
    parameter List<String> continuities default [];
    parameter Length crown domain [-1 m,1 m] default 0 m;
  }
  algorithm {
    operation fillSurface;
  }
}
