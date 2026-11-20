MT InterpolatingSpline {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Interpolate 2 to 128 ordered distinct points with a native nonperiodic B-spline. The calling MT owns the point-generation law."; }
  methodSignature {
    input List<Point> points source configuration.points;
    output SplineCurve spline;
  }
  configuration {
    parameter List<Point> points required;
  }
  algorithm {
    operation interpolatingSpline;
    arguments { points = inputs.points; }
  }
}
