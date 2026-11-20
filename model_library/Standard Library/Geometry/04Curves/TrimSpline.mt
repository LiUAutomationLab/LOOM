MT TrimSpline {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Retain an ordered normalized parameter interval of a native spline, preserving the exact underlying curve."; }
  methodSignature {
    input SplineCurve curve source configuration.curve;
    input Real start source configuration.start;
    input Real end source configuration.end;
    output SplineCurve spline;
  }
  configuration {
    parameter SplineCurve curve required;
    parameter Real start default 0.1;
    parameter Real end default 0.9;
  }
  algorithm {
    operation trimSpline;
    arguments { curve = inputs.curve; start = inputs.start; end = inputs.end; }
  }
}
