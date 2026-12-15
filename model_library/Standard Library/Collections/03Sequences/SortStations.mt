MT SortStations {
  descriptor {
    version "0.5"; usage Template;
  }
  about { summary "MT-authored ascending position sort retaining complete records and rejecting duplicate positions."; useWhen "Sort a list of station records by ascending position, rejecting any duplicate positions."; }
  outputs {
    value List<Station> stations source parameters.stations;
    output List<Station> stations source steps.ordered;
  }
  steps {
    check distinct([s.position for s in inputs.stations]);
    let List<Station> ordered = sortBy(inputs.stations, "position");
  }
  parameters {

    parameter List<Station> stations required;
  }
}
