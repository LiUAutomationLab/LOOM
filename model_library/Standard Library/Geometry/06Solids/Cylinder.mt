MT Cylinder {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Native closed circular cylinder on an oriented straight Line. End caps are flat; radius is a physical length. No curved sweep, hollow section or rounded cap is implied. diameter above zero sizes it by its diameter instead of radius. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it). From a round face it runs along the face (a pin in a hole, a sleeve on a shaft) from the end nearest the click, from a straight edge along the edge, from a circular edge out of the material from the rim's centre (out of a hole, off the end of a shaft). height above zero makes it that long (negative: the other way); 0 keeps the length of the line, the face or the edge (a circular edge: its diameter). radius 0 takes the radius of the round face or hole rim clicked (a pin that fits the hole); the panel sets it to 0 when you click one. With no axis and no click it stands on the origin along +Z (100 mm tall when height is 0)."; useWhen "Create a solid cylinder when you have a specific axis line and a constant radius."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Line axis optional;
    parameter Length radius domain [0 m,10 m] default 0.08 m;
    parameter Length diameter domain [0 m,20 m] default 0 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Length height domain [-100 m,100 m] default 0 m;
  }
  algorithm {
    operation cylinder;
  }
}
