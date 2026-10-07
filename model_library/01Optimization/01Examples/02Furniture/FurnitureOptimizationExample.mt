MT FurnitureOptimizationExample {
  naturalLanguage {
    summary "Declares an illustrative furniture optimization study over size and mass.";
    concepts {
      Optimization.Example;
    }
  }

  configuration {
    parameter String objective default "minimumMass";
    parameter Integer samples domain [2, 10000] default 50;
  }

  implementation mock {
    designClass = "Engineering.Examples.Furniture.Table";
    doeClass = "Optimization.DOE.DOEGenerator";
    optimizerClass = "Optimization.Optimizers.Optimizer";
    objective = configuration.objective;
    samples = configuration.samples;
  }
}
