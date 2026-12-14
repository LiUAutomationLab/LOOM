MT ExtrudeToPlane {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile from its plane up to another plane: the distance is worked out for you, so the solid always ends exactly on the target (a face's plane, an offset plane). Offset goes past the target (positive) or stops short of it (negative). The target plane must cross the extrusion direction. startOffset starts the extrusion that far off the profile plane along its normal (the end still stops at the target plane plus offset, so the solid is shorter by it). fromPlane (a list of one plane: a face plane from Plane from face, an offset plane) starts the extrusion on that plane instead of the profile plane: the profile is carried through to it, and a tilted start plane gives a tilted start face."; useWhen "Use it to extrude a profile to a specific plane, such as a face's plane or an offset plane."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Plane toPlane required;
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
    parameter Length startOffset domain [-1000 m,1000 m] default 0 mm;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter List<Plane> fromPlane default [];
  }
  algorithm {
    operation extrudeToPlane;
  }
}
