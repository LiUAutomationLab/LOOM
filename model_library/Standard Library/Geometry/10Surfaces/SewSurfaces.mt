MT SewSurfaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joins surfaces along the edges they share (within the tolerance) into one surface that need not be closed: the panels of a skin made one. Use StitchSurfaces when they close a volume."; useWhen "Join separate surface panels into one open skin; for a closed volume use StitchSurfaces."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter List<Surface> surfaces required;
    parameter Length tolerance domain [0.000000001 m,0.01 m] default 0.001 mm;
  }
  algorithm {
    operation sewSurfaces;
  }
}
