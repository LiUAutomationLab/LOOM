MT FormingDie {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal standard die by name, pressed into the base flange at a point: louvre (a bridge 24 x 8 x 3 mm), lance (a tab 18 x 7, raised 3 mm), dimple (a spherical cap 8 mm across, 2 mm), bead (a rounded rib 5 wide and 30 long, 2 mm), round emboss, square emboss (10 mm, 2 mm) and slot emboss (24 x 8, 2 mm). scale multiplies every size of the die; rotation turns it about the point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter String die domain ["louvre", "lance", "dimple", "bead", "round emboss", "square emboss", "slot emboss"] default "louvre";
    parameter Real scale domain [0.1,20] default 1;
    parameter Angle rotation default 0 deg;
  }
  algorithm {
    operation sheetNamedDie;
  }
}
