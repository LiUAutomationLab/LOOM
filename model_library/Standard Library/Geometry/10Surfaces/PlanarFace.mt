MT PlanarFace {
  descriptor { usage Template; }
  naturalLanguage { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; useWhen "Use it to create a flat surface from a closed profile, for a curved patch use BilinearPatch."; }
  methodSignature {
    value ClosedProfile profile source configuration.profile;
    output Surface surface;
  }
  configuration {
    parameter ClosedProfile profile required;
  }
  algorithm {
    operation planarSurface;
  }
}
