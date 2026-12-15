MT VariablePipe {
  descriptor {
    version "0.4"; usage Template;
  }
  about { summary "B1 variable-radius open loft from ordered stations; only declared class outputs are public."; }
  outputs {
    output Surface skin source steps.loft.surface;
    output List<Station> stations source steps.ordered.stations;
    output List<Profile> sections source steps.sections.profiles;
    output Integer count source steps.size.count;
  }
  parameters {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }

  steps {
    module Collections.Sequences.LinearStations stations;
    module Collections.Sequences.SortStations ordered;
    module Collections.Lists.CountItems<Station> size;
    module Geometry.Profiles.CircularSections sections;
    module Geometry.Surfaces.LoftSurface loft;

    stations.count = inputs.stationCount;
    stations.length = inputs.length;
    stations.radius = inputs.radius;
    stations.variation = inputs.variation;
    ordered.stations = steps.stations.stations;

    size.items = steps.ordered.stations;
    sections.stations = steps.ordered.stations;
    loft.profiles = steps.sections.profiles;
  }
}
