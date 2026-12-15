MT CircularSection {
  descriptor {
    version "0.5"; usage Template;
  }
  about { summary "One section composed in MT from existing PointXYZ, PlaneThroughPointNormal and CircleProfile methods."; useWhen "Use it to build a circular profile from a position, radius, and normal vector when you need a library class."; }
  outputs {
    value Length position source parameters.position;
    value Length radius source parameters.radius;
    value Real nx source parameters.nx; value Real ny source parameters.ny; value Real nz source parameters.nz;
    output Profile profile source steps.circle.profile;
  }
  parameters {
    parameter Length position default 0 m;
    parameter Length radius domain [0.001 m, 500 m] default 1 m;
    parameter Real nx default 1;
    parameter Real ny default 0;
    parameter Real nz default 0;
  }

  steps {
    module Geometry.Points.PointXYZ center;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    module Geometry.Profiles.CircleProfile circle;

    center.x = inputs.position;
    center.y = 0 m;
    center.z = 0 m;
    plane.point = steps.center.point;
    plane.nx = inputs.nx;
    plane.ny = inputs.ny;
    plane.nz = inputs.nz;
    circle.centerPoint = steps.center.point;
    circle.plane = steps.plane.plane;
    circle.radius = inputs.radius;
  }
}
