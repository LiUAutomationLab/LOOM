MT Wedge {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Open CASCADE wedge (BRepPrimAPI_MakeWedge): a block sizeX by sizeY on the floor at the corner, sizeZ high, whose top is narrowed in X to topLength, starting topOffset from the corner. topLength 0 is a ramp with a sharp ridge; topLength equal to sizeX is a plain box. The volume is sizeY x sizeZ x (sizeX + topLength) / 2. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a tapered block where the top is narrower than the base, like a rib or wedge."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point corner required;
    parameter Length sizeX domain [0.000001 m,1000 m] default 100 mm;
    parameter Length sizeY domain [0.000001 m,1000 m] default 50 mm;
    parameter Length sizeZ domain [0.000001 m,1000 m] default 40 mm;
    parameter Length topLength domain [0 m,1000 m] default 0 m;
    parameter Length topOffset domain [-1000 m,1000 m] default 0 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation wedge;
  }
}
