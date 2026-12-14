MT ExtrudeTwoSides {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile a different distance on each side of its plane: distance along the plane normal, distance2 the other way. Extrude both ways is the equal-halves case. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to extrude a profile different distances on each side of its plane, unlike ExtrudeSymmetric which uses equal distances."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [0 m,1000 m] default 10 mm;
    parameter Length distance2 domain [0 m,1000 m] default 5 mm;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation extrudeTwoSides;
  }
}
