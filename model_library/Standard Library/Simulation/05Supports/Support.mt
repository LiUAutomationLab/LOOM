MT Support {
  descriptor { role Declaration; }
  about {
    summary "How a design is held: which degrees of freedom are fixed, and where.";
    concepts {
      Simulation.Support;
    }
  }

  parameters {
    parameter String kind domain ["fixed", "pinned", "roller", "symmetry", "elastic"] default "fixed";
    parameter String location default "";
    parameter List<Length> at default [];
    parameter List<Real> normal default [];
    parameter Length reach domain [0 m, 10 m] default 0 m;
    parameter List<Integer> dofs default [1, 1, 1, 1, 1, 1];
  }

}
