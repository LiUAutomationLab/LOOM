MT RoundSection {
  descriptor { usage Template; }
  about { summary "One round section across the X axis: a circle of the given radius around the centre (x, 0 m, height), in the plane facing +X."; }
  outputs {
    value Length x source parameters.x;
    value Length radius source parameters.radius;
    value Length height source parameters.height;
    output Profile profile source steps.ring.profile;
  }
  parameters {
    parameter Length x default 6 m;
    parameter Length radius domain [0.001 m, 10 m] default 1 m;
    parameter Length height default 0 m;
  }
  steps {
    module Geometry.Points.PointXYZ centre;
    centre.x = inputs.x;
    centre.z = inputs.height;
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
