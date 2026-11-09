MT MyFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage, built step by step in the LOOM fuselage tutorials."; }
  methodSignature {
    input Length radius source configuration.radius;
    output SplineCurve upperArc source algorithm.upper.arc;
    output SplineCurve lowerArc source algorithm.lower.arc;
  }
  configuration {
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 m;
    centre.y = 0 m;
    centre.z = 0 m;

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
