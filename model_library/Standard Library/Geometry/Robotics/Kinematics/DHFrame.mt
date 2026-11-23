MT DHFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Classical DH transform Rz(theta) Tz(d) Tx(a) Rx(alpha), written as an MT frame composition."; }
  methodSignature {
    input RigidFrame frame source configuration.frame;
    input Angle theta source configuration.theta;
    input Length a source configuration.a;
    input Length d source configuration.d;
    input Angle alpha source configuration.alpha;
    output RigidFrame frame source algorithm.step.frame;
  }
  configuration {
    parameter RigidFrame frame required;
    parameter Angle theta default 0 deg;
    parameter Length a default 0 m;
    parameter Length d default 0 m;
    parameter Angle alpha default 0 deg;
  }
  algorithm {
    module Geometry.Planes.ComposeFrame step;
    step.parent = inputs.frame;
    step.origin = {coordinates: [inputs.a * cos(inputs.theta),inputs.a * sin(inputs.theta),inputs.d]};
    step.axes = [[cos(inputs.theta),sin(inputs.theta),0 / 1],[-sin(inputs.theta) * cos(inputs.alpha),cos(inputs.theta) * cos(inputs.alpha),sin(inputs.alpha)],[sin(inputs.theta) * sin(inputs.alpha),-cos(inputs.theta) * sin(inputs.alpha),cos(inputs.alpha)]];
  }
}
