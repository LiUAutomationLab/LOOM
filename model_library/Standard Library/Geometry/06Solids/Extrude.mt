MT Extrude {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "One extrude for a boss or a cut, with its choices combined as in SolidWorks: From, Direction 1, Direction 2, Draft, Thin and Operation. From: the sketch plane, an offset from it (fromOffset along the plane normal), or another plane (fromPlane, a list of one plane: a face plane, an offset plane). Direction 1 goes along the plane normal (reverse turns it) to its end: blind (distance), through all (through every target body, or the upTo body), up to next (the next face; for a cut, through the next run of material only), up to vertex (vertex: the plane through it square to the extrusion), up to face (at: a point on the face of the upTo body or the first target, flat or curved), offset from surface (the face moved by offset), up to body (upTo: ends on the first face of it), up to plane (toPlane; a tilted plane gives a tilted end) or mid plane (distance is the whole thickness, half each way). offset goes past a face, vertex, plane, the next face or the body (positive) or stops short of it (negative); a cut up to next ignores it. Direction 2 (end2, none by default) goes the other way with an end of its own (distance2, at2, vertex2, toPlane2, offset2). draft and draft2 lean the side walls of each direction (positive narrows the solid as it grows). thin makes the outline a wall wall thick: inside the outline, centred on it, outside it, or both (wall inside, wall2 outside). operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them. The older extrude and cut classes stay for files that use them. For offset from surface, offsetMode translate (the default) slides the face along the extrusion; offset makes a true offset of it along its own normals; flipOffset turns that offset the other way (Reverse offset), on either direction. From can also be a vertex (fromVertex: the plane through it square to the sketch normal) or a surface (fromAt: a point on a face of fromSolid or the first target, flat or curved: the extrusion starts on the face). The direction of extrusion can follow a line (alongAxis: a sketch line, an axis) or a click on a straight edge or round face (alongAt, on alongSolid or the first target) instead of the sketch normal; the depth is then measured along it (blind, through all or an up-to end; not with a draft or a thin wall). contours picks the regions of the sketch to extrude: a point in each region (its outline and the holes in it; a point inside a hole extrudes that inner region); none (the default) extrudes the whole sketch. depthFrom start (with from plane, a plane parallel to the sketch) measures the depths of both directions from the start plane, so Direction 2 goes back from it; sketch plane (the default) measures them from the sketch plane. A thin wall can have a draft: both its faces lean by it."; useWhen "Use it for any extrusion or extruded cut, above all when end conditions, a draft, a thin wall or a second direction are combined."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter String from domain ["sketch plane", "offset", "plane", "vertex", "surface"] default "sketch plane";
    parameter Length fromOffset domain [-1000 m,1000 m] default 0 mm;
    parameter List<Plane> fromPlane default [];
    parameter Boolean reverse default false;
    parameter String end domain ["blind", "through all", "up to next", "up to vertex", "up to face", "offset from surface", "up to body", "up to plane", "mid plane"] default "blind";
    parameter Length distance domain [0 m,1000 m] default 10 mm;
    parameter List<Solid> upTo default [];
    parameter List<Point> at default [];
    parameter List<Point> vertex default [];
    parameter List<Plane> toPlane default [];
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
    parameter Angle draft domain [-89 deg,89 deg] default 0 deg;
    parameter String end2 domain ["none", "blind", "through all", "up to next", "up to vertex", "up to face", "offset from surface", "up to body", "up to plane"] default "none";
    parameter Length distance2 domain [0 m,1000 m] default 10 mm;
    parameter List<Point> at2 default [];
    parameter List<Point> vertex2 default [];
    parameter List<Plane> toPlane2 default [];
    parameter Length offset2 domain [-1000 m,1000 m] default 0 mm;
    parameter Angle draft2 domain [-89 deg,89 deg] default 0 deg;
    parameter Boolean thin default false;
    parameter Length wall domain [0.000001 m,1000 m] default 2 mm;
    parameter String wallSide domain ["inside", "centre", "outside", "both"] default "inside";
    parameter Length wall2 domain [0 m,1000 m] default 0 mm;
    parameter String offsetMode domain ["translate", "offset"] default "translate";
    parameter Boolean flipOffset default false;
    parameter List<Point> fromVertex default [];
    parameter List<Point> fromAt default [];
    parameter Solid fromSolid optional;
    parameter Line alongAxis optional;
    parameter List<Point> alongAt default [];
    parameter Solid alongSolid optional;
    parameter List<Point> contours default [];
    parameter String depthFrom domain ["sketch plane", "start"] default "sketch plane";
  }
  algorithm {
    operation extrudeUnified;
  }
}
