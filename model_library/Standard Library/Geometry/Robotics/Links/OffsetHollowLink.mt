MT OffsetHollowLink {
  descriptor { classId "1b2674c774d5eacd571f57848fe24624ff2979a8f1c2e0450decbe79c3dfdccd"; usage Template; }
  naturalLanguage { summary "A replaceable link construction; the common adapter and actuator-dependent receiving housing are reused."; }
  methodSignature {
    implements Geometry.Robotics.Interfaces.RobotLinkConstructor {
      item source configuration.item;
      result source algorithm.body.result;
    }
  }
  configuration {
    parameter RobotLinkRequest item required;
  }
  algorithm {
    module Geometry.Robotics.Links.AdaptiveLink body;
    body.item = inputs.item; body.offset = 0.07 m;
  }
}
