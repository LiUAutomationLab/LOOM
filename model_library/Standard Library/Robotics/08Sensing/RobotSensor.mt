MT RobotSensor {
  descriptor { role Declaration; }
  about {
    summary "A laser scanner, camera or inertial unit placed in the cell or carried by the tool, simulated from the model.";
    concepts {
      Robotics.Sensor;
    }
  }

  parameters {
    parameter String kind domain ["lidar", "camera", "imu"] default "lidar";
    parameter String on default "";
    parameter Real rate domain [0, 10000] default 10;
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface signal;
    expose interface signal.contract as signalPort cardinality [1, 1];
  }

}
