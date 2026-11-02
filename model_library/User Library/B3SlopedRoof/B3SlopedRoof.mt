MT B3SlopedRoof {
  descriptor { usage Template; }
  naturalLanguage { summary "Five editable trusses, a structured transpose and corresponding-joint cross beams. Inspect the TrussArray MT to change the spacing or height laws."; }
  methodSignature {
    value Integer trussCount source configuration.trussCount;
    value Integer runCount source configuration.runCount;
    value Length length source configuration.length;
    value Length spacing source configuration.spacing;
    value Length baseHeight source configuration.baseHeight;
    value Length heightStep source configuration.heightStep;
    value Length jointRadius source configuration.jointRadius;
    output List<Curve> beams source algorithm.trusses.beams;
    output List<Solid> joints source algorithm.trusses.joints;
    output List<Curve> crossBeams source algorithm.crossLinks.curves;
    output List<List<Curve>> trussBeams source algorithm.trusses.beamRows;
    output List<List<Point>> jointRows source algorithm.trusses.jointRows;
    output List<List<Point>> jointColumns source algorithm.columns.columns;
    output List<List<Solid>> jointSolids source algorithm.trusses.jointSolids;
  }
  configuration {
    parameter Integer trussCount domain [2,16] default 5;
    parameter Integer runCount domain [2,32] default 8;
    parameter Length length domain [0.01 m,100 m] default 8 m;
    parameter Length spacing domain [0.01 m,100 m] default 2 m;
    parameter Length baseHeight domain [0.01 m,100 m] default 2 m;
    parameter Length heightStep default 0.25 m;
    parameter Length jointRadius domain [0.000001 m,1 m] default 0.04 m;
  }

  algorithm {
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
    columns.rows = algorithm.trusses.jointRows;
    crossLinks.rows = algorithm.columns.columns;
  }
}
