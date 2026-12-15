MT Parameterization {
  descriptor { implementation Primitive; }
  about {
    summary "Evaluates a supplied curve at a normalized parameter and exposes the resulting point."; useWhen "Use it to find the exact point on a curve at a specific normalized parameter value.";
    concepts {
      Geometry.Curve;
      Geometry.Point3D;
    }
  }

  outputs {
    input Curve curve cardinality [1, 1];
    value Ratio ratio source parameters.parameter;
    output Point point;
  }

  parameters {
    parameter Ratio parameter domain [0, 1] default 0.5;
  }

  steps {
    operation parameterizeCurve;
    arguments {
      curve = inputs.curve;
      parameter = inputs.ratio;
    }
  }

}
