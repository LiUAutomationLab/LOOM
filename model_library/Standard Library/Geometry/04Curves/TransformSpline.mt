MT TransformSpline {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Scale a native spline along XYZ by positive factors, then translate it. Preserve its knots, degree and rational weights."; }
  methodSignature {
    input SplineCurve curve source configuration.curve;
    input List<Real> factors source configuration.factors;
    input Point origin source configuration.origin;
    output SplineCurve spline;
  }
  configuration {
    parameter SplineCurve curve required;
    parameter List<Real> factors default [1, 1, 1];
    parameter Point origin default {coordinates: [0 m, 0 m, 0 m]};
  }
  algorithm {
    operation transformSpline;
    arguments { curve = inputs.curve; factors = inputs.factors; origin = inputs.origin; }
  }
}
