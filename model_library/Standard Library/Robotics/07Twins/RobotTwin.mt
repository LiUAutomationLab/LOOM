MT RobotTwin {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A source of live joint values for a robot model: simulated, or read only from a controller.";
    concepts {
      Robotics.Twin;
    }
  }

  configuration {
    parameter String source domain ["sim", "rtde"] default "sim";
    parameter String arm default "";
    parameter Real rate domain [0, 1000] default 30;
  }

  engineering {
    module Robotics.Interfaces.ControllerInterface controller;
    require interface controller.contract as controllerPort cardinality [0, 1];
  }

}
