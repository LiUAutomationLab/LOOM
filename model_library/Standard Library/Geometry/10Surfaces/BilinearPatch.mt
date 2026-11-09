MT BilinearPatch {
  descriptor { usage Template; }
  naturalLanguage { summary "Explicit native geometry operation; modelling coordinates and sampling choices are supplied by MT."; }
  methodSignature {
    input Point p00 source configuration.p00;
    input Point p10 source configuration.p10;
    input Point p01 source configuration.p01;
    input Point p11 source configuration.p11;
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
    arguments {
      p00 = inputs.p00;
      p10 = inputs.p10;
      p01 = inputs.p01;
      p11 = inputs.p11;
    }
  }
}
