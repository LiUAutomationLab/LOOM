MT LiveLink {
  descriptor { role Declaration; }
  about {
    summary "The open model moved by joint values that arrive from elsewhere: a program played over and over, a ROS 2 robot or a UR controller.";
    concepts {
      Robotics.Twin;
    }
  }

  parameters {
    parameter String source domain ["program", "rosbridge", "rtde"] default "program";
    parameter String address default "";
    parameter Time timeout domain [0.1 s, 60 s] default 2 s;
  }

  engineering {
    module Robotics.Interfaces.ControllerInterface controller;
    require interface controller.contract as controllerPort cardinality [0, 1];
  }

}
