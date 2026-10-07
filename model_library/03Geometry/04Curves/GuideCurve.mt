MT GuideCurve {
  naturalLanguage {
    summary "Provides a named spline suitable for guiding a sweep or loft operation.";
    concepts {
      Geometry.SplineCurve;
    }
  }

  geometryObjects {
    module Geometry.Interfaces.SplineInputInterface guideInput;
    module Geometry.Interfaces.CurveInterface resultInterface;
    require interface guideInput.contract as guideInputPort cardinality [1, 1];
    expose interface resultInterface.contract as guidePort cardinality [0, 64];
    output Curve guide {
      requires {
        guideInputPort;
      }
      realization auto;
    }
  }
  geometryMethods {
    module Geometry.Curves.SplineCurve curve;
    bindings {
      curve.splineInput.contract = guideInput.contract;
      resultInterface.contract.curve = curve.spline;
    }
  }
}
