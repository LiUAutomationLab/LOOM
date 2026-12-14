MT KinematicChain {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Links joined by joints, from a base to a tool flange.";
    concepts {
      Robotics.KinematicChain;
    }
  }

  configuration {
    parameter Integer joints domain [1, 32] default 6;
    parameter String convention domain ["DH", "modified DH", "screw axes"] default "DH";
  }

}
