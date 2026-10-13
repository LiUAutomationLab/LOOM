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
    designClass = "Examples.Engineering.Aircraft.Aircraft";
    doeClass = "Optimization.DOE.DOEGenerator";
    optimizerClass = "Optimization.Optimizers.Optimizer";
    objective = configuration.objective;
    samples = configuration.samples;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
