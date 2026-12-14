MT Workcell {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A robot with its fixtures, parts, fences and safety zones in one frame.";
    concepts {
      Robotics.Workcell;
    }
  }

  engineering {
    module Robotics.Interfaces.RobotInterface robot;
    require interface robot.contract as robotPort cardinality [1, 8];
  }

}
