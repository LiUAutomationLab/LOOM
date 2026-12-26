MT RobotStation extends Robotics.Cells.Workcell {
  descriptor { role Declaration; }
  about {
    summary "What a robot model is set up with in its cell: tool point and payload, joint limits, poses, targets, scene, programs, sensors and the safety distance.";
    concepts {
      Robotics.Workcell;
    }
  }

  parameters {
    parameter Length safetyDistance domain [0 mm, 10000 mm] default 0 mm;
    parameter Integer targets domain [0, 1000] default 0;
    parameter Integer programs domain [0, 100] default 0;
  }

}
