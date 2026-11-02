MT VariablePipe {
  descriptor {
    version "0.4"; usage Template;
  }
  naturalLanguage { summary "B1 variable-radius open loft from ordered stations; only declared class outputs are public."; }
  methodSignature {
    value Integer stationCount source configuration.stationCount;
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Ratio variation source configuration.variation;
    output Surface skin source algorithm.loft.surface;
    output List<Station> stations source algorithm.ordered.stations;
    output List<Profile> sections source algorithm.sections.profiles;
    output Integer count source algorithm.size.count;
  }
  configuration {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }

  algorithm {
    module Collections.LinearStations stations;
    module Collections.SortStations ordered;
    module Collections.CountItems<Station> size;
    module Geometry.Profiles.CircularSections sections;
    module Geometry.Operations.LoftSurface loft;

    stations.count = configuration.stationCount;
    stations.length = configuration.length;
    stations.radius = configuration.radius;
    stations.variation = configuration.variation;
    ordered.stations = algorithm.stations.stations;

    size.items = algorithm.ordered.stations;
    sections.stations = algorithm.ordered.stations;
    loft.profiles = algorithm.sections.profiles;
  }
}
