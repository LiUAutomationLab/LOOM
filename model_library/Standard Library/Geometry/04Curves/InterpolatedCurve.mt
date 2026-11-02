MT InterpolatedCurve {
  descriptor { usage Template; }
  naturalLanguage { summary "Native open B-spline interpolation through all ordered input points, with measured interpolation error."; }
  methodSignature {
    value List<Point> points source configuration.points;
    output Curve curve;
  }
  configuration {
    parameter List<Point> points required;
  }
  algorithm {
    operation interpolatedCurve;
    arguments { points = inputs.points; }
  }
}
