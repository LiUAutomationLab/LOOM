MT FeatureRevolve {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Feature revolve (Open CASCADE BRepFeat_MakeRevol): the profile turned about the axis by angle (360 deg for all round) and added to (operation add) or cut from (cut) the solid: a collar or a groove that knows the faces of the part it sits on. axisAt (a click on axisSolid, or on the solid itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it)."; useWhen "Use it to add a collar or groove by turning a profile about an axis, unlike RevolveCut which only removes material."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Line axis optional;
    parameter Angle angle domain [0.001 deg,360 deg] default 360 deg;
    parameter String operation domain ["add", "cut"] default "add";
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation featureRevolve;
  }
}
