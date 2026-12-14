MT ChamferVertex {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A corner chamfer (vertex chamfer), as in other CAD programs: the corner where three or more edges meet is cut off by the plane through the points distance along each of those edges. at picks the corners (a point at or near each). The cut is flat, so the corner gets one triangular (or many-sided) face; material is kept. distance2 and distance3 (not 0) give the second and third edges a distance of their own (a corner chamfer with three distances), the edges taken in the order of the axis each runs most along: X, then Y, then Z; 0 uses distance."; useWhen "Use it to break a sharp corner of a block, a bracket or a die with one flat cut across it, instead of chamfering the edges."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length distance domain [0.000001 m,10 m] default 2 mm;
    parameter Length distance2 domain [0 m,10 m] default 0 mm;
    parameter Length distance3 domain [0 m,10 m] default 0 mm;
  }
  algorithm {
    operation chamferVertex;
  }
}
