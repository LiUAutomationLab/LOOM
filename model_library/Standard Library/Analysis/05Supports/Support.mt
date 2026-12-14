MT Support {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "How a design is held: which degrees of freedom are fixed, and where.";
    concepts {
      Analysis.Support;
    }
  }

  configuration {
    parameter String kind domain ["fixed", "pinned", "roller", "symmetry", "elastic"] default "fixed";
    parameter String location default "";
  }

}
