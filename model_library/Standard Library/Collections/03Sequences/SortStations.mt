MT SortStations {
  descriptor {
    version "0.5"; usage Template;
  }
  naturalLanguage { summary "MT-authored ascending position sort retaining complete records and rejecting duplicate positions."; useWhen "Sort a list of station records by ascending position, rejecting any duplicate positions."; }
  methodSignature {
    value List<Station> stations source configuration.stations;
    output List<Station> stations source algorithm.ordered;
  }
  algorithm {
    check distinct([s.position for s in inputs.stations]);
    let List<Station> ordered = sortBy(inputs.stations, "position");
  }
  configuration {

    parameter List<Station> stations required;
  }
}
