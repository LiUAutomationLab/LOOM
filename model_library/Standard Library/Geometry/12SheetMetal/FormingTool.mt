MT FormingTool {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal forming tool: a ready-made punch (round: a flat-topped cone, square: a flat-topped pyramid, slot: a long pyramid size long and width wide, dome: a cap of a sphere size across, bead: a rounded rib size wide and width long) height high pressed into the base flange at a point."; useWhen "Use it to press a standard round, square, or slot punch into a sheet at a specific point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter String shape domain ["round", "square", "slot", "dome", "bead"] default "round";
    parameter Length size domain [0.001 m,10 m] default 0.02 m;
    parameter Length width domain [0 m,0.5 m] default 0 m;
    parameter Length height domain [0.001 m,10 m] default 0.006 m;
    parameter Angle rotation default 0 deg;
  }
  algorithm {
    operation sheetFormingTool;
  }
}
