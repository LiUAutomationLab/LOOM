MT EndEffector {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "What a robot holds at its tool flange: gripper, torch, spindle, and its tool centre point.";
    concepts {
      Robotics.EndEffector;
    }
  }

  configuration {
    parameter String kind domain ["gripper", "vacuum", "welding torch", "spindle", "tool changer"] default "gripper";
    parameter Mass mass domain [0 kg, 1000 kg] default 1 kg;
  }

  engineering {
    module Robotics.Interfaces.RobotInterface robot;
    require interface robot.contract as flangePort cardinality [1, 1];
  }

}
