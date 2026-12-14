MT BilinearPatch {
  descriptor { usage Template; }
  naturalLanguage { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Point p00 required;
    parameter Point p10 required;
    parameter Point p01 required;
    parameter Point p11 required;
  }
  algorithm {
    operation bilinearSurface;
  }
}
