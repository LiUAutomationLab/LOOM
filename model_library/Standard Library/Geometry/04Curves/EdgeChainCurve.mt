MT EdgeChainCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "One curve along edges of a solid or of a surface (give one of the two): the edges nearest the points in at (pick them in the 3D view, in any order) joined end to end, each kept exact (lines, arcs, B-splines). Use it as the path of a sweep, a guide of a loft, a boundary of a patch or filler, or anywhere a curve is wanted along a body. length is its length along the edges. The edges must meet end to end; a closed chain (a hole rim, a face outline) gives a closed curve."; useWhen "Use it to extract a single exact curve from a solid or a surface, such as the edge the next patch starts from, by picking the specific edges you want to join."; }
  outputs {
    output Curve curve;
    output Length length;
  }
  parameters {
    parameter Solid solid optional;
    parameter Surface surface optional;
    parameter List<Point> at required;
  }
  steps {
    operation edgeChainCurve;
  }
}
