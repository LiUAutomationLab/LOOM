MT ExtrudeUpToNext {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile (lines, arcs, circles, splines, with holes) from its plane until it meets the next face of a solid, and joins it to that solid: no distance to type and no face to pick, so the boss always ends on the solid even when the solid changes. It grows along the plane normal (for the XZ front plane that is -Y, toward the viewer); reverse = true grows it the other way. The profile must start outside the solid, and the solid must lie ahead of all of the profile, or an error says so. For a chosen face use Extrude to face; for a plane use Extrude to plane. operation join (the default) fuses it with the solid; new keeps it as a body of its own; cut takes it out of the targets and intersect keeps what it shares with them (targets: picked in the 3D view). offset ends it that far past the face it meets (negative: short of it)."; useWhen "Use it to extend a profile into a solid until it hits the next face, without typing a distance or picking a target."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Boolean reverse default false;
    parameter String operation domain ["join", "new", "cut", "intersect"] default "join";
    parameter List<Solid> targets default [];
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
  }
  algorithm {
    operation extrudeUpToNext;
  }
}
