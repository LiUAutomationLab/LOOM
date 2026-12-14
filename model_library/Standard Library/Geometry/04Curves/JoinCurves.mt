MT JoinCurves {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joins curves that meet end to end, in the order given, into one B-spline curve (each is turned to start where the one before it ends)."; useWhen "Use it to merge separate curves that already meet end-to-end into one B-spline, for a curve along solid edges use EdgeChainCurve."; }
  methodSignature {
    values configuration;
    output Curve curve;
  }
  configuration {
    parameter List<Curve> curves required;
  }
  algorithm {
    operation joinCurves;
  }
}
