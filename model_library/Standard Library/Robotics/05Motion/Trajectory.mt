MT Trajectory {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A path of waypoints a robot follows, with how it moves between them.";
    concepts {
      Robotics.Trajectory;
    }
  }

  configuration {
    parameter String motion domain ["joint", "linear", "circular"] default "joint";
    parameter Real speed domain [0, 100] default 0.25;
  }

}
