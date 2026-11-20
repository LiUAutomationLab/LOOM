MT StraightHollowLink {
  descriptor { classId "ca7a8201861914b417942600bb74825d21aa9fb0327cf852d95f62f1712f3872"; usage Template; }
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
    body.item = inputs.item; body.offset = 0 m;
  }
}
