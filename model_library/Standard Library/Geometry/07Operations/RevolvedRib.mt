MT RevolvedRib {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A rib on a round part (Open CASCADE BRepFeat_MakeRevolutionForm): points is the open free edge of the rib, from a point on the part to a point on the part, in one plane through the axis, for example from a hub out to a flange. path gives that edge as a sketch drawn on a plane through the axis, instead of points. The rib is thickness wide, half on each side of that plane, and follows the round faces it stands on. axisAt (a click on axisSolid, or on the solid itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); on a hub, click its round face."; useWhen "Add a rib to a round part where the free edge lies in a plane through the axis."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter List<Point> points default [];
    parameter Length thickness domain [0.000001 m,1 m] default 2 mm;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Curve path optional;
  }
  algorithm {
    operation revolvedRib;
  }
}
