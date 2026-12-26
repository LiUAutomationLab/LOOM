MT LoadCase {
  descriptor { role Declaration; }
  about {
    summary "A named set of loads that act on a design together.";
    concepts {
      Simulation.LoadCase;
    }
  }

  parameters {
    parameter String name default "LC1";
    parameter Real factor domain [0, 100] default 1;
    parameter Real gravity domain [0, 10] default 1;
    parameter String combine default "";
  }

}
