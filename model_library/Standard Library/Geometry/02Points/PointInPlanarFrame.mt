MT PointInPlanarFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Map local XYZ coordinates through a planar frame's translation and heading about Z."; }
  methodSignature {
    input PlanarFrame frame source configuration.frame;
    input Length x source configuration.x;
    input Length y source configuration.y;
    input Length z source configuration.z;
    output Point point source algorithm.world.point;
  }
  configuration {
    parameter PlanarFrame frame required;
    parameter Length x default 0 m;
    parameter Length y default 0 m;
    parameter Length z default 0 m;
  }
  algorithm {
    module Geometry.Points.PointOffset world;
    world.referencePoint = inputs.frame.origin;
    world.dx = inputs.x * cos(inputs.frame.heading) - inputs.y * sin(inputs.frame.heading);
    world.dy = inputs.x * sin(inputs.frame.heading) + inputs.y * cos(inputs.frame.heading);
    world.dz = inputs.z;
  }
}
