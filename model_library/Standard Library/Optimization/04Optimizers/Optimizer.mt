MT Optimizer {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Defines an optimization request without coupling the MT class to one solver implementation.";
    concepts {
      Optimization.Optimizer;
    }
  }

  configuration {
    parameter String method domain ["nsga2", "random_search", "simplex", "surrogate", "none"] default "nsga2";
    parameter Integer maximumEvaluations domain [1, 1000000] default 1000;
    parameter Real tolerance domain [0, 1] default 0.0001;
    parameter Integer population domain [2, 10000] default 20;
    parameter Integer seed domain [0, 2147483647] default 1;
  }

  implementation mock {
    operation = "optimize";
    method = configuration.method;
    maximumEvaluations = configuration.maximumEvaluations;
    tolerance = configuration.tolerance;
    population = configuration.population;
    seed = configuration.seed;
  }

}
