MT LoftedBend {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Native sheet-metal lofted bend: sheet lofted from one closed polygon profile to another (the same number of points in the same order), open at both ends, thickness thick inward. A flat pattern is not made yet."; useWhen "Use it to transition a sheet from one closed polygon profile to another with the same number of points."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter ClosedProfile profileA required;
    parameter ClosedProfile profileB required;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Real kFactor domain [0,1] default 0.44;
  }
  steps {
    operation sheetLoftedBend;
  }
}
