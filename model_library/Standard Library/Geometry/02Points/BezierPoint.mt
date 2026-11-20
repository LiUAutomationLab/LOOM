MT BezierPoint {
  descriptor { usage Template; }
  naturalLanguage { summary "Evaluate the cubic Bernstein polynomial in MT; the curve control polygon remains explicit."; }
  methodSignature {
    input List<Point> controlPoints source configuration.controlPoints;
    input Real parameter source configuration.parameter;
    output Point point source algorithm.point.point;
  }
  configuration {
    parameter List<Point> controlPoints required;
    parameter Real parameter domain [0, 1] default 0.5;
  }
  algorithm {
    check count(inputs.controlPoints) == 4;
    let Real u = inputs.parameter;
    let Real v = 1 - u;
    let List<Length> xyz = [v * v * v * inputs.controlPoints[0].coordinates[k] + 3 * v * v * u * inputs.controlPoints[1].coordinates[k] + 3 * v * u * u * inputs.controlPoints[2].coordinates[k] + u * u * u * inputs.controlPoints[3].coordinates[k] for k in range(3)];
    module Geometry.Points.PointXYZ point;
    point.x = xyz[0]; point.y = xyz[1]; point.z = xyz[2];
  }
}
