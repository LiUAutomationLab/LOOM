MT LineEndpoint {
  descriptor { implementation Primitive; }
  about {
    summary "Returns the end point of a directed finite line."; useWhen "Use it to get the endpoint of a directed finite line, for points along a curve use PointOnCurve.";
    concepts { Geometry.Point3D; Geometry.Line3D; }
  }
  outputs {
    input Line line cardinality [1, 1];
    output Point point;
  }
  steps {
    operation lineEndpoint;
    arguments {
      line = inputs.line;
    }
  }
}
