MT SheetGusset {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal gusset: a stiffening dent pressed across a bend from its outside, as SolidWorks' sheet metal gusset. Put the point on the bend (its round part) where the gusset goes along it. Inside the bend a flat ramp joins the two panels, from depth back along the panel the bend hangs on to height up the flange, both measured from the inside virtual sharp (height 0: the same as depth); over width the outside is pressed in so the sheet stays one thickness, and a side wall one thickness thick closes each end. Bends of 30 to 150 degrees. The flat pattern is the blank as it was before the gusset."; useWhen "Use it to stiffen a bent bracket at its bend without adding a separate part, for a strip pressed into a flat panel use Stiffening rib."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length width domain [0.0005 m,1 m] default 0.008 m;
    parameter Length depth domain [0.001 m,1 m] default 0.01 m;
    parameter Length height domain [0 m,1 m] default 0 m;
  }
  algorithm {
    operation sheetGusset;
  }
}
