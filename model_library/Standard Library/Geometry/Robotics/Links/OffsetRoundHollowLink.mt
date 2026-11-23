MT OffsetRoundHollowLink {
  descriptor { usage Template; }
  naturalLanguage { summary "A rounded tubular link with reused actuator-dependent output adapter and receiving housing."; }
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
    body.item = inputs.item; body.offset = 0.04 m; body.circular = true;
  }
}
