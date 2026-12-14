MT Box {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native axis-aligned box from a corner point and three sizes along X, Y and Z. A negative size runs the box the other way from the corner (sizeZ = -100 mm hangs below it); a size of zero is refused. anchor centre reads the corner point as the centre of the box, so it stays centred when it is resized. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a simple rectangular block defined by a corner point and three axis-aligned dimensions."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point corner required;
    parameter Length sizeX domain [-1000 m,1000 m] default 1 m;
    parameter Length sizeY domain [-1000 m,1000 m] default 1 m;
    parameter Length sizeZ domain [-1000 m,1000 m] default 1 m;
    parameter String anchor domain ["corner", "centre"] default "corner";
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation box;
  }
}
