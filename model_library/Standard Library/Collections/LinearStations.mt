MT LinearStations {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Deterministic +X stations with paired radii and stable indices; bounded count 2 to 64."; }
  methodSignature {
    value Integer count;
    value Length length;
    value Length radius;
    value Ratio variation;
    output List<Station> stations;
    output List<Length> positions;
    output List<Length> radii;
    output Integer count;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output GeometryCollection result { realization auto; }
    operation linearStations;
  }
}
