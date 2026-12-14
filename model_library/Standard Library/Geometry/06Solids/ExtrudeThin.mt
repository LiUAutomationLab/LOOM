MT ExtrudeThin {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile into a thin wall: the outline stays where it is and the wall is measured inward from it, so a rectangle becomes an open-ended tube, a circle a pipe. Use it for channels, ducts and sleeves. A wall that is thicker than the profile can hold is refused. side chooses where the wall goes: inside the outline (the default), centred on it, outside it, or both (wall inside and wall2 outside). operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a hollow tube or pipe from a closed profile, keeping the outline fixed while measuring the wall thickness inward."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [-1000 m,1000 m] default 10 mm;
    parameter Length wall domain [0.000001 m,1000 m] default 2 mm;
    parameter String side domain ["inside", "centre", "outside", "both"] default "inside";
    parameter Length wall2 domain [0 m,1000 m] default 0 mm;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation extrudeThin;
  }
}
