MT ExtrudeDrafted {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile with its side walls leaning by a draft angle, so a moulded or cast part can leave its tool. A positive angle narrows the solid as it grows, a negative one widens it. The distance is the height of the solid; a negative distance grows the other way. An angle that would close the profile before the distance is reached is refused. distance2 above zero also grows the profile that far the other way, drafted by angle2 (0 = the same angle): a part drafted to both halves of a mould. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. corners is the corner rule where the walls grow apart (a negative angle widening a corner): round (the default) rounds them, the outline offset with arcs; natural runs the side faces on until they meet in sharp corners; tangent continues the two boundary tangents until they meet."; useWhen "Use it to extrude a profile with side walls leaning by a draft angle, so a moulded or cast part can leave its tool."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [-1000 m,1000 m] default 10 mm;
    parameter Angle angle domain [-89 deg,89 deg] default 3 deg;
    parameter Length distance2 domain [0 m,1000 m] default 0 mm;
    parameter Angle angle2 domain [-89 deg,89 deg] default 0 deg;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter String corners domain ["round", "natural", "tangent"] default "round";
  }
  algorithm {
    operation extrudeDrafted;
  }
}
