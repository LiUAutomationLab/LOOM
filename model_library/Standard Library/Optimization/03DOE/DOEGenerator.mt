MT DOEGenerator {
  descriptor { role Declaration; }
  about {
    summary "Defines a reusable design-of-experiments request over selected configurable parameters.";
    aliases {
      "design of experiments";
      "DOE";
    }
    concepts {
      Optimization.ExperimentGenerator;
    }
  }

  parameters {
    parameter Integer sampleCount domain [2, 100000] default 100;
    parameter String method default "LatinHypercube";
    parameter Integer randomSeed domain [0, 2147483647] default 0;
  }

  implementation mock {
    operation = "generateDesignPoints";
    samples = parameters.sampleCount;
    method = parameters.method;
    seed = parameters.randomSeed;
  }

}
