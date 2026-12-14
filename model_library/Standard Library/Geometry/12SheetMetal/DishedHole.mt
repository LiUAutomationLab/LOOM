MT DishedHole {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal dished lightening hole: a conical dish diameter across at the sheet's lower face and depth high (measured to the top of the dish's inner surface, as a forming tool's height is), narrowing to openingDiameter, with a hole of that size through its top. The sheet is pressed from the lower face up, so the dish stands on the side the flanges bend toward. The blank is flat."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length diameter domain [0.002 m,10 m] default 0.05 m;
    parameter Length openingDiameter domain [0.001 m,10 m] default 0.03 m;
    parameter Length depth domain [0.001 m,10 m] default 0.003 m;
  }
  algorithm {
    operation sheetDishedHole;
  }
}
