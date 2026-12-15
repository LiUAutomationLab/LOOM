MT SplineCurve {
  descriptor { implementation Primitive; }
  about {
    summary "Creates an open or closed spline through an ordered point set with optional endpoint tangency."; useWhen "Use it to create a spline through points with optional endpoint tangency, for a curve that must pass exactly through all points use InterpolatedCurve.";
    concepts {
      Geometry.SplineCurve;
    }
  }

  outputs {
    input Point points cardinality [2, *];
    input Plane startTangencyPlane cardinality [0, 1];
    input Plane endTangencyPlane cardinality [0, 1];
    value Real startTangencyStrength source parameters.startTangencyStrength optional;
    value Real endTangencyStrength source parameters.endTangencyStrength optional;
    value Real startTangentX source parameters.startTangentX optional;
    value Real startTangentY source parameters.startTangentY optional;
    value Real startTangentZ source parameters.startTangentZ optional;
    value Real endTangentX source parameters.endTangentX optional;
    value Real endTangentY source parameters.endTangentY optional;
    value Real endTangentZ source parameters.endTangentZ optional;
    value SplineType splineType source parameters.splineType;
    value Boolean closed source parameters.closed;
    output SplineCurve spline;
  }

  parameters {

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

  steps {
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
