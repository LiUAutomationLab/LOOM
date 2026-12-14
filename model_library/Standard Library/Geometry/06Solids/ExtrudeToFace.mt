MT ExtrudeToFace {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile from its plane up to a face of a solid, wherever that face is: the distance is worked out so the new solid ends exactly on the face, which may be flat or curved. solid is the part that holds the face; at is a point on the face (pick it in the 3D view). The face must cross the whole profile, or an error says so. For a flat target plane use Extrude to plane. offset goes past the face (positive) or stops short of it (negative): the face moved that far along the extrusion. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. offsetMode translate (the default) slides the face along the extrusion by offset; offset makes a true offset of the face along its own normals, so a curved face keeps the same gap everywhere. flipOffset turns the offset the other way (Reverse offset)."; useWhen "Use it to extrude a profile until it meets a specific face of a solid, whether that face is flat or curved."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter List<Point> at required;
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter String offsetMode domain ["translate", "offset"] default "translate";
    parameter Boolean flipOffset default false;
  }
  algorithm {
    operation extrudeToFace;
  }
}
