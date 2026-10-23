MT VariablePipe {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "B1 variable-radius open loft from ordered stations; only declared class outputs are public."; }
  methodSignature {
    value Integer stationCount source configuration.stationCount;
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Ratio variation source configuration.variation;
    output Surface skin source geometry.loft;
    output List<Station> stations source geometry.ordered.stations;
    output List<Profile> sections source geometry.sections.profiles;
    output Integer count source configuration.stationCount;
  }
  configuration {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Collections.LinearStations stations {
      count = configuration.stationCount; length = configuration.length;
      radius = configuration.radius; variation = configuration.variation;
    };
    module Collections.StationPairs paired {
      positions = geometry.stations.positions; radii = geometry.stations.radii;
    };
    module Collections.SortStations ordered { stations = geometry.paired.stations; };
    module Geometry.Profiles.CircularSections sections { stations = geometry.ordered.stations; };
    module Geometry.Operations.LoftSurface loft { profiles = geometry.sections.profiles; };
    output Surface loft { realization auto; }
    operation compositePointLine;
  }
}
