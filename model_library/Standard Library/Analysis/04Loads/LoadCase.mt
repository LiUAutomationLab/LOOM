MT LoadCase {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A named set of loads that act on a design together.";
    concepts {
      Analysis.LoadCase;
    }
  }

  configuration {
    parameter String name default "LC1";
    parameter Real factor domain [0, 100] default 1;
  }

}
