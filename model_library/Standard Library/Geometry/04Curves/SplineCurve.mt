MT SplineCurve {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Native open two-endpoint cubic Hermite spline with explicit tangent vectors. Strength is endpoint derivative magnitude divided by endpoint chord length. Multi-point, closed and tangency-plane modes are not executable yet.";
    concepts {
      Geometry.SplineCurve;
    }
  }

  methodSignature {
    input List<Point> points source configuration.points;
    input Plane startTangencyPlane cardinality [0, 1];
    input Plane endTangencyPlane cardinality [0, 1];
    input Real startTangencyStrength source configuration.startTangencyStrength optional;
    input Real endTangencyStrength source configuration.endTangencyStrength optional;
    input Real startTangentX source configuration.startTangentX optional;
    input Real startTangentY source configuration.startTangentY optional;
    input Real startTangentZ source configuration.startTangentZ optional;
    input Real endTangentX source configuration.endTangentX optional;
    input Real endTangentY source configuration.endTangentY optional;
    input Real endTangentZ source configuration.endTangentZ optional;
    input SplineType splineType source configuration.splineType;
    input Boolean closed source configuration.closed;
    output SplineCurve spline;
  }

  configuration {
    parameter List<Point> points required;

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
