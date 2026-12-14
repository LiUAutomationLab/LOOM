MT LineEndpoint {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Returns the end point of a directed finite line."; useWhen "Use it to get the endpoint of a directed finite line, for points along a curve use PointOnCurve.";
    concepts { Geometry.Point3D; Geometry.Line3D; }
  }
  methodSignature {
    input Line line cardinality [1, 1];
    output Point point;
  }
  algorithm {
    operation lineEndpoint;
    arguments {
      line = inputs.line;
    }
  }
}
