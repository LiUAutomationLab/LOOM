MT PlanarFace {
  descriptor { usage Template; }
  naturalLanguage { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; }
  methodSignature {
    value ClosedProfile profile source configuration.profile;
    output Surface surface;
  }
  configuration {
    parameter ClosedProfile profile required;
  }
  algorithm {
    operation planarSurface;
    arguments {
      profile = inputs.profile;
    }
  }
}
