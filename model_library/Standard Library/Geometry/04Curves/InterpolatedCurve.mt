MT InterpolatedCurve {
  descriptor { usage Template; }
  naturalLanguage { summary "Native open B-spline interpolation through all ordered input points, with measured interpolation error."; useWhen "Use it to create a B-spline that passes exactly through every ordered point, unlike FitCurve which stays within a tolerance."; }
  methodSignature {
    value List<Point> points source configuration.points;
    output Curve curve;
  }
  configuration {
    parameter List<Point> points required;
  }
  algorithm {
    operation interpolatedCurve;
  }
}
