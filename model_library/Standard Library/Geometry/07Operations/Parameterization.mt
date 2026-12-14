MT Parameterization {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Evaluates a supplied curve at a normalized parameter and exposes the resulting point."; useWhen "Use it to find the exact point on a curve at a specific normalized parameter value.";
    concepts {
      Geometry.Curve;
      Geometry.Point3D;
    }
  }

  methodSignature {
    input Curve curve cardinality [1, 1];
    value Ratio ratio source configuration.parameter;
    output Point point;
  }

  configuration {
    parameter Ratio parameter domain [0, 1] default 0.5;
  }

  algorithm {
    operation parameterizeCurve;
    arguments {
      curve = inputs.curve;
      parameter = inputs.ratio;
    }
  }

}
