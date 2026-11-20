MT TrimBezierCurve {
  descriptor { usage Template; }
  naturalLanguage { summary "Exact cubic subcurve. MT evaluates endpoint positions and derivatives to supply the trimmed Bezier control polygon."; }
  methodSignature {
    input SplineCurve curve source configuration.curve;
    input Real start source configuration.start;
    input Real end source configuration.end;
    output SplineCurve spline source algorithm.trimmed.spline;
  }
  configuration {
    parameter SplineCurve curve required;
    parameter Real start domain [0, 1] default 0.1;
    parameter Real end domain [0, 1] default 0.9;
  }
  algorithm {
    check inputs.start < inputs.end;
    module Geometry.Points.BezierPoint first;
    first.controlPoints = inputs.curve.controlPoints; first.parameter = inputs.start;
    module Geometry.Points.BezierPoint last;
    last.controlPoints = inputs.curve.controlPoints; last.parameter = inputs.end;
    let List<Point> poles = [first.point];
    for each side in range(2) {
      let Real u = if side == 0 then inputs.start else inputs.end;
      let Real v = 1 - u;
      let List<Point> p = inputs.curve.controlPoints;
      let List<Length> derivative = [3 * v * v * (p[1].coordinates[k] - p[0].coordinates[k]) + 6 * v * u * (p[2].coordinates[k] - p[1].coordinates[k]) + 3 * u * u * (p[3].coordinates[k] - p[2].coordinates[k]) for k in range(3)];
      let Point endPoint = if side == 0 then first.point else last.point;
      let Real sign = if side == 0 then 1 else -1;
      append {coordinates: [endPoint.coordinates[k] + sign * (inputs.end - inputs.start) * derivative[k] / 3 for k in range(3)]} to poles;
    }
    append last.point to poles;
    module Geometry.Curves.BezierCurve trimmed;
    trimmed.controlPoints = poles;
  }
}
