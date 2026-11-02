MT B1VariableThicknessPipe {
  descriptor {
    version "0.4"; usage Instance;
  }
  naturalLanguage { summary "B1: ordered deterministic station lists, circular sections and an Open CASCADE open ruled loft."; }
  methodSignature {
    value Integer stationCount source configuration.stationCount;
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Ratio variation source configuration.variation;
    output Surface skin source algorithm.pipe.skin;
    output List<Station> stations source algorithm.pipe.stations;
    output List<Profile> sections source algorithm.pipe.sections;
    output Integer count source algorithm.pipe.count;
  }
  configuration {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }

  algorithm {
    module GrasshopperBenchmarks.library.VariablePipe pipe;

    pipe.stationCount = configuration.stationCount;
    pipe.length = configuration.length;
    pipe.radius = configuration.radius;
    pipe.variation = configuration.variation;
  }
}
