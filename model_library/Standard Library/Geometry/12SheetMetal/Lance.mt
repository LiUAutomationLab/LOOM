MT Lance {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal lance: a tab of the base flange length long and width wide, slit along both long sides and across its free end and raised height at that end; it stays attached at the other end and slopes up over run. rotation turns it about the point. The blank has the three slits."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length length domain [0.001 m,10 m] default 0.018 m;
    parameter Length width domain [0.001 m,10 m] default 0.007 m;
    parameter Length height domain [0.0005 m,10 m] default 0.003 m;
    parameter Length run domain [0 m,10 m] default 0 m;
    parameter Length slit domain [0 m,0.01 m] default 0 m;
    parameter Angle rotation default 0 deg;
  }
  algorithm {
    operation sheetLance;
  }
}
