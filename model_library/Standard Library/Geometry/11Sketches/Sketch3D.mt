MT Sketch3D {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A 3D sketch: a path through space from statements point NAME X Y Z, line NAME P Q, arc NAME P M Q (from P through M to Q) and spline NAME P1 P2 ..., the edges joined end to end in the order written. Use the path for sweeps, pipes, cables and wires that do not lie in one plane."; useWhen "Use it to define a path through 3D space with points, lines, arcs, or splines, unlike 2D sketches on a plane."; }
  methodSignature {
    values configuration;
    output Curve path;
    output Length length;
  }
  configuration {
    parameter List<String> entities required;
  }
  algorithm {
    operation sketch3D;
  }
}
