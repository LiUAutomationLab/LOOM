MT SplineCurve {
  naturalLanguage {
    summary "Creates an open or closed spline through an ordered point set with optional endpoint tangency.";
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
    value Real startTangentX optional;
    value Real startTangentY optional;
    value Real startTangentZ optional;
    value Real endTangentX optional;
    value Real endTangentY optional;
    value Real endTangentZ optional;
    value SplineType splineType source configuration.splineType;
    value Boolean closed source configuration.closed;
    output SplineCurve spline;
  }

  configuration {
    parameter SplineType splineType default Interpolating;
    parameter Boolean closed default false;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.SplineInputInterface splineInput;
    module Geometry.Interfaces.CurveInterface resultInterface;
    require interface splineInput.contract as splineInputPort cardinality [1, 1];
    expose interface resultInterface.contract as curvePort cardinality [0, 64];
    output SplineCurve spline {
      requires {
        splineInputPort;
      }
      realization auto;
    }


    operation createSpline;
    arguments {
      points = collect(
        splineInput.contract.points[i],
        i = 1..count(splineInput.contract.points)
      );
      startTangencyPlane = splineInput.contract.startTangencyPlane;
      startTangencyStrength = splineInput.contract.startTangencyStrength;
      startTangentX = splineInput.contract.startTangentX;
      startTangentY = splineInput.contract.startTangentY;
      startTangentZ = splineInput.contract.startTangentZ;
      endTangencyPlane = splineInput.contract.endTangencyPlane;
      endTangencyStrength = splineInput.contract.endTangencyStrength;
      endTangentX = splineInput.contract.endTangentX;
      endTangentY = splineInput.contract.endTangentY;
      endTangentZ = splineInput.contract.endTangentZ;
      splineType = configuration.splineType;
      closed = configuration.closed;
    }
    bindings {
      resultInterface.contract.curve = spline;
    }

  }

}
