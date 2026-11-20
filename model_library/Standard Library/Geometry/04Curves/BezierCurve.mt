MT BezierCurve {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Construct an exact native cubic Bezier spline from four explicitly supplied control points."; }
  methodSignature {
    input List<Point> controlPoints source configuration.controlPoints;
    output SplineCurve spline;
  }
  configuration {
    parameter List<Point> controlPoints required;
  }
  algorithm {
    operation bezierCurve;
    arguments { controlPoints = inputs.controlPoints; }
  }
}
