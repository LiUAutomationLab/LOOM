MT Parameterization {
  naturalLanguage {
    summary "Evaluates a supplied curve at a normalized parameter and exposes the resulting point.";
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

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.CurveInterface source;
    module Geometry.Interfaces.PointInterface resultInterface;
    require interface source.contract as sourcePort cardinality [1, 1];
    expose interface resultInterface.contract as pointPort cardinality [0, 64];
    output Point3D point {
      requires {
        sourcePort;
      }
      realization auto;
    }


    operation parameterizeCurve;
    arguments {
      curve = source.contract.curve;
      parameter = configuration.parameter;
    }
    bindings {
      resultInterface.contract.point = point;
    }

  }

}
