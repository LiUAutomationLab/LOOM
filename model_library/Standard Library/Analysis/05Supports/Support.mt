MT Support {
  descriptor { role Declaration; }
  about {
    summary "How a design is held: which degrees of freedom are fixed, and where.";
    concepts {
      Analysis.Support;
    }
  }

  parameters {
    parameter String kind domain ["fixed", "pinned", "roller", "symmetry", "elastic"] default "fixed";
    parameter String location default "";
  }

}
