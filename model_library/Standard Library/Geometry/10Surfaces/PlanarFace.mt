MT PlanarFace {
  descriptor { usage Template; }
  about { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; useWhen "Use it to create a flat surface from a closed profile, for a curved patch use BilinearPatch."; }
  outputs {
    value ClosedProfile profile source parameters.profile;
    output Surface surface;
  }
  parameters {
    parameter ClosedProfile profile required;
  }
  steps {
    operation planarSurface;
  }
}
