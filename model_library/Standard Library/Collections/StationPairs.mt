MT StationPairs {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Strict zip of equally sized ordered length lists into indexed station records. No broadcast or repeat-last."; }
  methodSignature {
    value List<Length> positions;
    value List<Length> radii;
    output List<Station> stations;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; } output GeometryCollection result { realization auto; } operation stationPairs; }
}
