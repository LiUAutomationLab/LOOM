MT GuideCurve {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Provides a named spline suitable for guiding a sweep or loft operation."; useWhen "Create a named spline with endpoint tangency to guide a sweep or loft operation.";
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
    output SplineCurve guide;
  }

  algorithm {
    operation guideCurve;
    arguments { points = inputs.points; startTangencyPlane = inputs.startTangencyPlane; endTangencyPlane = inputs.endTangencyPlane; startTangencyStrength = inputs.startTangencyStrength; endTangencyStrength = inputs.endTangencyStrength; }
  }

  configuration {

    parameter Real startTangencyStrength optional;
    parameter Real endTangencyStrength optional;
  }
}
