MT Optimizer {
  naturalLanguage {
    summary "Defines an optimization request without coupling the MT class to one solver implementation.";
    concepts {
      Optimization.Optimizer;
    }
  }

  configuration {
    parameter String method default "CMAES";
    parameter Integer maximumEvaluations domain [1, 1000000] default 1000;
    parameter Real tolerance domain [0, 1] default 0.0001;
  }

  implementation mock {
    operation = "optimize";
    method = configuration.method;
    maximumEvaluations = configuration.maximumEvaluations;
    tolerance = configuration.tolerance;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
