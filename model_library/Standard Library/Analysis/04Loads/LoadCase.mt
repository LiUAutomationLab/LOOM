MT LoadCase {
  descriptor { role Declaration; }
  about {
    summary "A named set of loads that act on a design together.";
    concepts {
      Analysis.LoadCase;
    }
  }

  parameters {
    parameter String name default "LC1";
    parameter Real factor domain [0, 100] default 1;
  }

}
