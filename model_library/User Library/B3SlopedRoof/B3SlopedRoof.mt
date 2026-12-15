MT B3SlopedRoof {
  descriptor { usage Template; }
  about { summary "Five editable trusses, a structured transpose and corresponding-joint cross beams. Inspect the TrussArray MT to change the spacing or height laws."; }
  outputs {
    output List<Curve> beams source steps.trusses.beams;
    output List<Solid> joints source steps.trusses.joints;
    output List<Curve> crossBeams source steps.crossLinks.curves;
    output List<List<Curve>> trussBeams source steps.trusses.beamRows;
    output List<List<Point>> jointRows source steps.trusses.jointRows;
    output List<List<Point>> jointColumns source steps.columns.columns;
    output List<List<Solid>> jointSolids source steps.trusses.jointSolids;
  }
  parameters {
    parameter Integer trussCount domain [2,16] default 5;
    parameter Integer runCount domain [2,32] default 8;
    parameter Length length domain [0.01 m,100 m] default 8 m;
    parameter Length spacing domain [0.01 m,100 m] default 2 m;
    parameter Length baseHeight domain [0.01 m,100 m] default 2 m;
    parameter Length heightStep default 0.25 m;
    parameter Length jointRadius domain [0.000001 m,1 m] default 0.04 m;
  }

  steps {
    module B3SlopedRoof.library.TrussArray trusses;
    module Collections.Lists.Transpose<Point> columns;
    module Geometry.Curves.PolylineRows crossLinks;

    trusses.trussCount = inputs.trussCount;
    trusses.runCount = inputs.runCount;
    trusses.length = inputs.length;
    trusses.spacing = inputs.spacing;
    trusses.baseHeight = inputs.baseHeight;
    trusses.heightStep = inputs.heightStep;
    trusses.jointRadius = inputs.jointRadius;
    columns.rows = steps.trusses.jointRows;
    crossLinks.rows = steps.columns.columns;
  }
}
