MT SurfacePointNormal {
  descriptor { usage Template; }
  naturalLanguage { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; }
  methodSignature {
    value Surface surface source configuration.surface;
    value Real u source configuration.u;
    value Real v source configuration.v;
    output Point point;
    output List<Real> normal;
  }
  configuration {
    parameter Surface surface required;
    parameter Real u domain [0,1] default 0;
    parameter Real v domain [0,1] default 0;
  }
  algorithm {
    operation surfacePointNormal;
    arguments {
      surface = inputs.surface;
      u = inputs.u;
      v = inputs.v;
    }
  }
}
