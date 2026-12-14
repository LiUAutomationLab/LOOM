MT MyFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage, built step by step in the MT Studio fuselage tutorials."; }
  methodSignature {
    value Length radius source configuration.radius;
    output Point centrePoint source algorithm.centre.point;
    output Profile section source algorithm.ring.profile;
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

    module Geometry.Profiles.CircleProfile ring;
    ring.centerPoint = centre.point;
    ring.plane = plane.plane;
    ring.radius = inputs.radius;
  }
}
