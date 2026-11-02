MT StationPairs {
  descriptor {
    version "0.5"; usage Template;
  }
  naturalLanguage { summary "MT-authored strict zip into indexed station records; +X normals are declared here."; }
  methodSignature {
    value List<Length> positions source configuration.positions;
    value List<Length> radii source configuration.radii;
    output List<Station> stations source algorithm.stations;
  }
  algorithm {
    let List<Station> stations = [{index: pair[0], position: pair[1][0], radius: pair[1][1], normal: [1, 0, 0]} for pair in enumerate(zipStrict(inputs.positions, inputs.radii))];
  }
  configuration {

    parameter List<Length> positions required;
    parameter List<Length> radii required;
  }
}
