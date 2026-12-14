MT MotionTrace {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Motion trace: the path a point of the assembly took while a joint moved, as a polyline through the traced points. Motion trace (Assemble > Motion) writes the points it measured; the trace stays in the model as a curve to dimension against or to check clearance with."; useWhen "Use it to create a polyline curve from a list of points that a specific assembly point visited while a joint moved."; }
  methodSignature {
    values configuration;
    output Curve curve source algorithm.line.curve;
  }
  configuration {
    parameter List<Point> points required;
    parameter String name default "trace";
  }
  algorithm {
    check count(inputs.points) >= 2;
    module Geometry.Curves.Polyline line;
    line.points = inputs.points;
  }
}
