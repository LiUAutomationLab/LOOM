MT BilinearPatch {
  descriptor { usage Template; }
  about { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Point p00 required;
    parameter Point p10 required;
    parameter Point p01 required;
    parameter Point p11 required;
  }
  steps {
    operation bilinearSurface;
  }
}
