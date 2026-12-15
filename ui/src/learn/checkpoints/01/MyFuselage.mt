MT MyFuselage {
  descriptor { usage Template; }
  about { summary "My fuselage, built step by step in the LOOM fuselage tutorials."; }
  outputs {
    value Length radius source parameters.radius;
    output Point centrePoint source steps.centre.point;
    output Profile section source steps.ring.profile;
  }
  parameters {
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
  }
  steps {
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
