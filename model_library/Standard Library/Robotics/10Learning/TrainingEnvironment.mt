MT TrainingEnvironment {
  descriptor { role Declaration; }
  about {
    summary "A Gymnasium environment made from the robot model: reach a point with the tool, with masses, damping and the goal changed each reset.";
    concepts {
      Robotics.Learning;
    }
  }

  parameters {
    parameter String task domain ["reach"] default "reach";
    parameter Integer steps domain [1, 100000] default 200;
  }

}
