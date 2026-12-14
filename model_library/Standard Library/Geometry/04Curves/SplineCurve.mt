MT SplineCurve {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates an open or closed spline through an ordered point set with optional endpoint tangency."; useWhen "Use it to create a spline through points with optional endpoint tangency, for a curve that must pass exactly through all points use InterpolatedCurve.";
    concepts {
      Geometry.SplineCurve;
    }
  }

  methodSignature {
    input Point points cardinality [2, *];
    input Plane startTangencyPlane cardinality [0, 1];
    input Plane endTangencyPlane cardinality [0, 1];
    value Real startTangencyStrength source configuration.startTangencyStrength optional;
    value Real endTangencyStrength source configuration.endTangencyStrength optional;
    value Real startTangentX source configuration.startTangentX optional;
    value Real startTangentY source configuration.startTangentY optional;
    value Real startTangentZ source configuration.startTangentZ optional;
    value Real endTangentX source configuration.endTangentX optional;
    value Real endTangentY source configuration.endTangentY optional;
    value Real endTangentZ source configuration.endTangentZ optional;
    value SplineType splineType source configuration.splineType;
    value Boolean closed source configuration.closed;
    output SplineCurve spline;
  }

  configuration {

    parameter SplineType splineType default Interpolating;
    parameter Boolean closed default false;
    parameter Real startTangencyStrength optional;
    parameter Real endTangencyStrength optional;
    parameter Real startTangentX optional;
    parameter Real startTangentY optional;
    parameter Real startTangentZ optional;
    parameter Real endTangentX optional;
    parameter Real endTangentY optional;
    parameter Real endTangentZ optional;
  }

  algorithm {
    operation createSpline;
    arguments {
      points = inputs.points;
      startTangencyPlane = inputs.startTangencyPlane;
      endTangencyPlane = inputs.endTangencyPlane;
      startTangencyStrength = inputs.startTangencyStrength;
      endTangencyStrength = inputs.endTangencyStrength;
      startTangentX = inputs.startTangentX;
      startTangentY = inputs.startTangentY;
      startTangentZ = inputs.startTangentZ;
      endTangentX = inputs.endTangentX;
      endTangentY = inputs.endTangentY;
      endTangentZ = inputs.endTangentZ;
      splineType = inputs.splineType;
      closed = inputs.closed;
    }
  }

}
