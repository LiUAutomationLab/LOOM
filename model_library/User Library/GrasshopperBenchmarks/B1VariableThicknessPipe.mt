MT B1VariableThicknessPipe {
  descriptor { version "0.4"; usage Instance; }
  naturalLanguage { summary "B1: ordered deterministic station lists, circular sections and an Open CASCADE open ruled loft."; }
  configuration {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module GrasshopperBenchmarks.library.VariablePipe pipe {
      stationCount = configuration.stationCount; length = configuration.length;
      radius = configuration.radius; variation = configuration.variation;
    };
  }
}
