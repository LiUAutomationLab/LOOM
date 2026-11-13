MT InterpolatedCurve {
  descriptor { usage Template; }
  naturalLanguage { summary "Native open B-spline interpolation through all ordered input points, with measured interpolation error."; }
  methodSignature {
    implements Geometry.Interfaces.CurveThroughPointsConstructor {
      points source configuration.points;
      curve;
    }
  }
  configuration {
    parameter List<Point> points required;
  }
  algorithm {
    operation interpolatedCurve;
    arguments { points = inputs.points; }
  }
}
