MT GuideCurve {
  naturalLanguage {
    summary "Provides a named spline suitable for guiding a sweep or loft operation.";
    concepts {
      Geometry.SplineCurve;
    }
  }

  methodSignature {
    input Point points cardinality [2, *];
    input Plane startTangencyPlane cardinality [0, 1];
    input Plane endTangencyPlane cardinality [0, 1];
    value Real startTangencyStrength optional;
    value Real endTangencyStrength optional;
    output SplineCurve guide;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.SplineInputInterface guideInput;
    module Geometry.Interfaces.CurveInterface resultInterface;
    require interface guideInput.contract as guideInputPort cardinality [1, 1];
    expose interface resultInterface.contract as guidePort cardinality [0, 64];
    output SplineCurve guide {
      requires {
        guideInputPort;
      }
      realization auto;
    }


    module Geometry.Curves.SplineCurve curve;
    bindings {
      curve.splineInput.contract = guideInput.contract;
      resultInterface.contract.curve = curve.spline;
    }

  }

}
