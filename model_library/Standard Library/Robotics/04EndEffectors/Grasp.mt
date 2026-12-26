MT Grasp {
  descriptor { role Declaration; }
  about {
    summary "Where a two-finger gripper takes hold of a part: the two finger points, how wide the hand opens and the way it comes in.";
    concepts {
      Robotics.Grasp;
    }
  }

  parameters {
    parameter String part default "";
    parameter Length opening domain [0 mm, 1000 mm] default 50 mm;
    parameter Real friction domain [0, 2] default 0.5;
    parameter String approach default "from above";
  }

  engineering {
    module Robotics.Interfaces.RobotInterface robot;
    require interface robot.contract as flangePort cardinality [1, 1];
  }

}
