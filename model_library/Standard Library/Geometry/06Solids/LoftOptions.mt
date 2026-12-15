MT LoftOptions {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  about { summary "Loft with options (Open CASCADE ThruSections): a solid through the profiles in order. ruled makes flat sides between sections, otherwise a smooth skin; smoothing and continuity (C0, C1, C2) tune the smooth skin; startPoint and endPoint close the loft to a point (a nose, a spire, a pyramid); compatible lines up the start points of the sections so the skin does not twist. startTangent and endTangent (a length, 0 by default = none) make the skin leave the first or last section along a direction for that length before it bends toward the next section (a fuller, straighter end: drag the handle at the end of the loft in the 3D view); startDirection / endDirection says which way: normal (square to the section, heading into the loft; the default), vector (the direction given by startVector / endVector, a point whose coordinates are read as a direction) or none (ignore the length). The length must be shorter than the way to the next section. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. thin makes the loft a wall wall thick with the first and last sections left open (a duct, a funnel): inside the skin (wallSide inside, the default), outside it or centred on it (both); an end closed to a point stays shut. centreline carries the sections along that curve, square to it (a bent duct): draw each profile square to the centreline where it sits, the first at its start and the last at its end; not with a start or end point or tangent."; useWhen "Use it to loft through profiles when you need to control tangents, directions, or smoothing, unlike the straight-sided LoftSolid."; }
  outputs {
    value List<ClosedProfile> profiles source parameters.profiles;
    value List<Point> contours source parameters.contours;
    value Boolean ruled source parameters.ruled;
    value Boolean smoothing source parameters.smoothing;
    value String continuity source parameters.continuity;
    value Point startPoint source parameters.startPoint optional;
    value Point endPoint source parameters.endPoint optional;
    value Boolean compatible source parameters.compatible;
    value Length startTangent source parameters.startTangent;
    value Length endTangent source parameters.endTangent;
    value String startDirection source parameters.startDirection;
    value String endDirection source parameters.endDirection;
    value Point startVector source parameters.startVector optional;
    value Point endVector source parameters.endVector optional;
    value String operation source parameters.operation;
    value List<Solid> targets source parameters.targets;
    value Boolean thin source parameters.thin;
    value Length wall source parameters.wall;
    value String wallSide source parameters.wallSide;
    value Curve centreline source parameters.centreline optional;
    output Solid solid;
  }
  parameters {
    parameter List<ClosedProfile> profiles required;
    parameter List<Point> contours default [];
    parameter Boolean ruled default false;
    parameter Boolean smoothing default false;
    parameter String continuity domain ["C0", "C1", "C2"] default "C2";
    parameter Point startPoint optional;
    parameter Point endPoint optional;
    parameter Boolean compatible default true;
    parameter Length startTangent default 0 m;
    parameter Length endTangent default 0 m;
    parameter String startDirection domain ["normal", "vector", "none"] default "normal";
    parameter String endDirection domain ["normal", "vector", "none"] default "normal";
    parameter Point startVector optional;
    parameter Point endVector optional;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Boolean thin default false;
    parameter Length wall default 2 mm;
    parameter String wallSide domain ["inside", "outside", "both"] default "inside";
    parameter Curve centreline optional;
  }
  steps {
    operation loftOptions;
  }
}
