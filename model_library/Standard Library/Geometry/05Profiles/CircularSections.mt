MT CircularSections {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Ordered circles on +X station frames, with generated station provenance."; }
  methodSignature {
    value List<Station> stations;
    output List<Profile> profiles;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output GeometryCollection result { realization auto; }
    operation circularSections;
  }
}
