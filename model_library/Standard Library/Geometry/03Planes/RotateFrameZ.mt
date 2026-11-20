MT RotateFrameZ {
  descriptor { usage Template; }
  naturalLanguage { summary "Rotate a supplied frame about its own Z axis, preserving its origin."; }
  methodSignature {
    input RigidFrame frame source configuration.frame;
    input Angle angle source configuration.angle;
    output RigidFrame frame source algorithm.rotated.frame;
  }
  configuration {
    parameter RigidFrame frame required;
    parameter Angle angle default 0 deg;
  }
  algorithm {
    module Geometry.Planes.ComposeFrame rotated;
    rotated.parent = inputs.frame;
    rotated.axes = [[cos(inputs.angle),sin(inputs.angle),0 / 1],[-sin(inputs.angle),cos(inputs.angle),0 / 1],[0 / 1,0 / 1,1 / 1]];
  }
}
