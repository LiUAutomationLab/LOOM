MT SortStations {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Stable ascending position sort, preserving each station radius and identity."; }
  methodSignature {
    value List<Station> stations;
    output List<Station> stations;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output GeometryCollection result { realization auto; }
    operation sortStations;
  }
}
