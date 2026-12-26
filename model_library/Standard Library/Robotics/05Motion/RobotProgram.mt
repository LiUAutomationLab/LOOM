MT RobotProgram {
  descriptor { role Declaration; }
  about {
    summary "The steps a robot runs: moves to poses and targets, the gripper, things picked up and put down, waits and signals.";
    concepts {
      Robotics.Program;
    }
  }

  parameters {
    parameter Integer steps domain [0, 400] default 0;
    parameter String language domain ["urscript", "rapid", "krl", "csv", "json"] default "urscript";
    parameter Time cycleTime domain [0 s, 100000 s] default 0 s;
  }

  engineering {
    module Robotics.Interfaces.RobotInterface robot;
    require interface robot.contract as robotPort cardinality [1, 1];
  }

}
