MT CircularSection {
  descriptor {
    version "0.5"; usage Template;
  }
  naturalLanguage { summary "One section composed in MT from existing PointXYZ, PlaneThroughPointNormal and CircleProfile methods."; useWhen "Use it to build a circular profile from a position, radius, and normal vector when you need a library class."; }
  methodSignature {
    value Length position source configuration.position;
    value Length radius source configuration.radius;
    value Real nx source configuration.nx; value Real ny source configuration.ny; value Real nz source configuration.nz;
    output Profile profile source algorithm.circle.profile;
  }
  configuration {
    parameter Length position default 0 m;
    parameter Length radius domain [0.001 m, 500 m] default 1 m;
    parameter Real nx default 1;
    parameter Real ny default 0;
    parameter Real nz default 0;
  }

  algorithm {
    module Geometry.Points.PointXYZ center;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    module Geometry.Profiles.CircleProfile circle;

    center.x = inputs.position;
    center.y = 0 m;
    center.z = 0 m;
    plane.point = algorithm.center.point;
    plane.nx = inputs.nx;
    plane.ny = inputs.ny;
    plane.nz = inputs.nz;
    circle.centerPoint = algorithm.center.point;
    circle.plane = algorithm.plane.plane;
    circle.radius = inputs.radius;
  }
}
