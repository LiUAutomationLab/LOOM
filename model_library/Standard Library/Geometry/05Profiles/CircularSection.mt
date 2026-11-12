MT CircularSection {
  descriptor {
    version "0.5"; usage Template;
  }
  naturalLanguage { summary "One section composed in MT from existing PointXYZ, PlaneThroughPointNormal and CircleProfile methods."; concepts { Language.ReplaceableComponent; } }
  methodSignature {
    input Length position source configuration.position;
    input Length radius source configuration.radius;
    input Real nx source configuration.nx; input Real ny source configuration.ny; input Real nz source configuration.nz;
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
    replaceable module Geometry.Interfaces.PointConstructor center default Geometry.Points.PointXYZ;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    module Geometry.Profiles.CircleProfile circle;

    center.x = inputs.position;
    center.y = 0 m;
    center.z = 0 m;
    plane.point = center.point;
    plane.nx = inputs.nx;
    plane.ny = inputs.ny;
    plane.nz = inputs.nz;
    circle.centerPoint = center.point;
    circle.plane = plane.plane;
    circle.radius = inputs.radius;
  }
}
