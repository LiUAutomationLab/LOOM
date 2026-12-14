MT SamplingPlan {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Which design points a study runs before or instead of optimising.";
    concepts {
      Optimization.SamplingPlan;
    }
  }

  configuration {
    parameter String method domain ["random", "latin_hypercube", "halton", "sobol", "full_factorial", "central_composite"] default "latin_hypercube";
    parameter Integer samples domain [1, 100000] default 20;
    parameter Integer seed domain [0, 2147483647] default 0;
  }

}
