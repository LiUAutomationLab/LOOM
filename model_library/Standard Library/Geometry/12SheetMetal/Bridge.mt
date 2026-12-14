MT Bridge {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal bridge: a length x width strip of the base flange, slit along both long sides and raised height in the middle, its ends sloping run long. The blank has the two slits."; useWhen "Use it to add a raised strip with slits along both long sides, for a solid raised strip without slits use StiffeningRib."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length length domain [0.001 m,10 m] default 0.03 m;
    parameter Length width domain [0.001 m,10 m] default 0.01 m;
    parameter Length height domain [0.001 m,10 m] default 0.003 m;
    parameter Length run domain [0 m,0.5 m] default 0 m;
    parameter Length slit domain [0 m,0.05 m] default 0 m;
    parameter Angle rotation default 0 deg;
  }
  algorithm {
    operation sheetBridge;
  }
}
