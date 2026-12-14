MT VariablePipe {
  descriptor {
    version "0.4"; usage Template;
  }
  naturalLanguage { summary "B1 variable-radius open loft from ordered stations; only declared class outputs are public."; }
  methodSignature {
    values configuration;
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
    module Collections.Sequences.LinearStations stations;
    module Collections.Sequences.SortStations ordered;
    module Collections.Lists.CountItems<Station> size;
    module Geometry.Profiles.CircularSections sections;
    module Geometry.Surfaces.LoftSurface loft;

    stations.count = inputs.stationCount;
    stations.length = inputs.length;
    stations.radius = inputs.radius;
    stations.variation = inputs.variation;
    ordered.stations = algorithm.stations.stations;

    size.items = algorithm.ordered.stations;
    sections.stations = algorithm.ordered.stations;
    loft.profiles = algorithm.sections.profiles;
  }
}
