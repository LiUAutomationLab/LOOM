MT B1VariableThicknessPipe {
  descriptor {
    version "0.4"; usage Instance;
  }
  about { summary "B1: ordered deterministic station lists, circular sections and an Open CASCADE open ruled loft."; }
  outputs {
    output Surface skin source steps.pipe.skin;
    output List<Station> stations source steps.pipe.stations;
    output List<Profile> sections source steps.pipe.sections;
    output Integer count source steps.pipe.count;
  }
  parameters {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }

  steps {
    module GrasshopperBenchmarks.library.VariablePipe pipe;

    pipe.stationCount = inputs.stationCount;
    pipe.length = inputs.length;
    pipe.radius = inputs.radius;
    pipe.variation = inputs.variation;
  }
}
