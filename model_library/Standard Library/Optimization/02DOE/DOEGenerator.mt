MT DOEGenerator {
  naturalLanguage {
    summary "Defines a reusable design-of-experiments request over selected configurable parameters.";
    aliases {
      "design of experiments";
      "DOE";
    }
    concepts {
      Optimization.ExperimentGenerator;
    }
  }

  configuration {
    parameter Integer sampleCount domain [2, 100000] default 100;
    parameter String method default "LatinHypercube";
    parameter Integer randomSeed domain [0, 2147483647] default 0;
  }

  implementation mock {
    operation = "generateDesignPoints";
    samples = configuration.sampleCount;
    method = configuration.method;
    seed = configuration.randomSeed;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
