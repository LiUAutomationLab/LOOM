MT ExtrudeSymmetric {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile both ways from its plane, half the distance on each side, so the distance is the whole thickness and the solid is centred on the plane. Use it for a divider or web that sits on a mid-plane; Extrude goes one way only. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Pick it to extrude a profile equally on both sides of its plane, using the distance as the total thickness."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [0.000001 m,1000 m] default 10 mm;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation extrudeSymmetric;
  }
}
