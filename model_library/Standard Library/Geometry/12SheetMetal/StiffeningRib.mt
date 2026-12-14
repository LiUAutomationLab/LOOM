MT StiffeningRib {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal stiffening rib: a raised strip width wide on top and height high along a line in the base flange, its sides and ends sloping run long (the height when 0). The blank is flat."; useWhen "Use it to add a raised strip with sloping sides along a line, for a round bead use Bead."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Line path required;
    parameter Length height domain [0.001 m,10 m] default 0.003 m;
    parameter Length width domain [0.001 m,10 m] default 0.006 m;
    parameter Length run domain [0 m,0.5 m] default 0 m;
  }
  algorithm {
    operation sheetStiffeningRib;
  }
}
