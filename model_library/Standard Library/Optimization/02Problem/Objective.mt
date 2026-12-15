MT Objective {
  descriptor { role Declaration; }
  about {
    summary "A quantity the study minimises or maximises.";
    concepts {
      Optimization.Objective;
    }
  }

  parameters {
    parameter String quantity default "";
    parameter String goal domain ["min", "max"] default "min";
    parameter Real weight domain [0, 1000] default 1;
  }

}
