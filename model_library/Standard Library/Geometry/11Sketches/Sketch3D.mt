MT Sketch3D {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A 3D sketch: a path through space from statements point NAME X Y Z, line NAME P Q, arc NAME P M Q (from P through M to Q) and spline NAME P1 P2 ..., the edges joined end to end in the order written. Sizes (dim distance a b #0) and relations (parallel l1 X, online p f1) hold the points with the words of Sketch; #0 and @0 are entries of dimensions and angles, so a route follows the model parameters. fillet f1 all 10mm rounds its corners. corner, edge and face name places on a part of references, found by its picks at each build, so points held to them follow the part; plane, datum and spot name an entry of planes, axes and marks. A pick Face(\"mount\") names a joint origin of the part. ref distance a b measures only; with name:gap a later step reads it as route.sizes.gap. X, Y, Z are the axes, XY, XZ, YZ the planes, O the origin. Use the path for sweeps, pipes, cables and wires that do not lie in one plane. Statement reference: docs/architecture/MT_SKETCH_GRAMMAR.md."; useWhen "Use it to define a path through 3D space with points, lines, arcs, or splines, unlike 2D sketches on a plane."; }
  outputs {
    output Curve path;
    output Length length;
  }
  parameters {
    parameter List<String> entities required;
    parameter List<Length> dimensions default [];
    parameter List<Angle> angles default [];
    parameter List<Solid> references default [];
    parameter List<Point> picks default [];
    parameter List<Plane> planes default [];
    parameter List<Line> axes default [];
    parameter List<Point> marks default [];
  }
  steps {
    operation sketch3D;
  }
}
