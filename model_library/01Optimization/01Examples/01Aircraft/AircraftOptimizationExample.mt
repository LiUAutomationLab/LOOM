MT AircraftOptimizationExample {
  naturalLanguage {
    summary "Declares an illustrative aircraft design-of-experiments and optimization study.";
    concepts {
      Optimization.Example;
    }
  }

  configuration {
    parameter String objective default "minimumMass";
    parameter Integer samples domain [2, 10000] default 100;
  }

  implementation mock {
    designClass = "Engineering.Examples.Aircraft.Aircraft";
    doeClass = "Optimization.DOE.DOEGenerator";
    optimizerClass = "Optimization.Optimizers.Optimizer";
    objective = configuration.objective;
    samples = configuration.samples;
  }
}
