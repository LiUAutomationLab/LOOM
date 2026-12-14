MT FlangedHole {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal flanged (extruded) hole: a hole of the given diameter with a collar height high standing up round it, with the own wall of the sheet. The blank has a pilot hole of half the diameter."; useWhen "Use it to add a hole with a raised collar standing up from the sheet at a specific point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length diameter domain [0.001 m,10 m] default 0.006 m;
    parameter Length height domain [0.001 m,10 m] default 0.004 m;
  }
  algorithm {
    operation sheetFlangedHole;
  }
}
