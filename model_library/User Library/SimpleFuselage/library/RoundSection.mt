MT RoundSection {
  descriptor { usage Template; }
  naturalLanguage { summary "One round section across the X axis, made exactly as in SimpleFuselage: two half circles around the centre (0 m, height) at x, both from the left side (180 deg) to the right side, one over the top and one under the bottom."; }
  methodSignature {
    input Length x source configuration.x;
    input Length radius source configuration.radius;
    input Length height source configuration.height;
    output SplineCurve upper source algorithm.upper.arc;
    output SplineCurve lower source algorithm.lower.arc;
  }
  configuration {
    parameter Length x default 6 m;
    parameter Length radius domain [0.001 m, 10 m] default 1 m;
    parameter Length height default 0 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ centre;
    centre.x = inputs.x;
    centre.z = inputs.height;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    plane.point = centre.point;
    plane.nx = 1;
    plane.ny = 0;
    plane.nz = 0;

    module Geometry.Curves.ArcCurve upper;
    upper.centerPoint = centre.point;
    upper.plane = plane.plane;
    upper.radius = inputs.radius;
    upper.startAngle = 180 deg;
    upper.endAngle = 0 deg;
    module Geometry.Curves.ArcCurve lower;
    lower.centerPoint = centre.point;
    lower.plane = plane.plane;
    lower.radius = inputs.radius;
    lower.startAngle = 180 deg;
    lower.endAngle = 360 deg;
  }
}
