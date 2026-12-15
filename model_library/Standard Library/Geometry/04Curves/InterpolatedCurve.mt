MT InterpolatedCurve {
  descriptor { usage Template; }
  about { summary "Native open B-spline interpolation through all ordered input points, with measured interpolation error."; useWhen "Use it to create a B-spline that passes exactly through every ordered point, unlike FitCurve which stays within a tolerance."; }
  outputs {
    value List<Point> points source parameters.points;
    output Curve curve;
  }
  parameters {
    parameter List<Point> points required;
  }
  steps {
    operation interpolatedCurve;
  }
}
