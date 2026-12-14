MT Cone {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native flat-capped cone or frustum along an oriented straight axis. The start and end radii may differ, and one may be zero; use it for tapered tubes, nozzles and spoke nipples. entry diameter sizes it by diameterStart and diameterEnd instead of the radii. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it). It starts (radiusStart) at the end of the face or straight edge nearest the click, or on a circular edge's centre going out of the material. height above zero makes it that long (negative: the other way); 0 keeps the length of the line, the face or the edge (a circular edge: its diameter). With no axis and no click it stands on the origin along +Z (100 mm tall when height is 0)."; useWhen "Use it to create a solid with two different circular radii along a straight axis, for a tapered shoulder."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Line axis optional;
    parameter Length radiusStart domain [0 m,100 m] default 0.05 m;
    parameter Length radiusEnd domain [0 m,100 m] default 0.02 m;
    parameter String entry domain ["radius", "diameter"] default "radius";
    parameter Length diameterStart domain [0 m,200 m] default 0.1 m;
    parameter Length diameterEnd domain [0 m,200 m] default 0.04 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Length height domain [-100 m,100 m] default 0 m;
  }
  algorithm {
    operation cone;
  }
}
