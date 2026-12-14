MT EdgeChainCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "One curve along edges of a solid: the edges nearest the points in at (pick them in the 3D view, in any order) joined end to end, each kept exact (lines, arcs, B-splines). Use it as the path of a sweep, a guide of a loft, a boundary of a patch or filler, or anywhere a curve is wanted along a body. length is its length along the edges. The edges must meet end to end; a closed chain (a hole rim, a face outline) gives a closed curve."; useWhen "Use it to extract a single exact curve from a solid by picking the specific edges you want to join."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  algorithm {
    operation edgeChainCurve;
  }
}
