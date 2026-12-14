MT CrossBreak {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal cross break: a length x width rectangle of the base flange centred on a point pushed up height to a shallow pyramid (height at most a quarter of the shorter side), so its diagonals are creases. The blank is flat."; useWhen "Use it to add a shallow, four-sided pyramid bump to a sheet flange at a specific point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length length domain [0.001 m,10 m] default 0.04 m;
    parameter Length width domain [0.001 m,10 m] default 0.03 m;
    parameter Length height domain [0.001 m,10 m] default 0.002 m;
    parameter Angle rotation default 0 deg;
  }
  algorithm {
    operation sheetCrossBreak;
  }
}
