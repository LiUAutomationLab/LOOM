MT ExtrudeToPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile from its plane up to a vertex or a point (Point at vertex, a picked point): the end of the solid lies on the plane through the point square to the extrusion direction (parallel to the profile plane). Offset goes past the point (positive) or stops short of it (negative). fromPlane (a list of one plane) starts the extrusion on that plane instead of the profile plane. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it when you have a specific vertex or point and need the extrusion to end exactly on the plane through that point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Point point required;
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
    parameter List<Plane> fromPlane default [];
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation extrudeToPoint;
  }
}
