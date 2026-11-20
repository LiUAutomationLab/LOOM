MT CurvePoint {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Evaluate a native spline at a normalized parameter in [0,1]. Parameter fraction is not arc-length fraction."; }
  methodSignature {
    input SplineCurve curve source configuration.curve;
    input Real parameter source configuration.parameter;
    output Point point;
  }
  configuration {
    parameter SplineCurve curve required;
    parameter Real parameter default 0.5;
  }
  algorithm {
    operation curvePoint;
    arguments { curve = inputs.curve; parameter = inputs.parameter; }
  }
}
