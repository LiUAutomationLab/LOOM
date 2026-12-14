MT ScrewJoint {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Screw joint: the part (as drawn) turns about the axis line by angle and advances pitch per turn along it, one motion with one value. hand right advances toward the axis end for a positive turn (counter-clockwise seen from the end), left backs off. angleMin and angleMax are its stops. offset is how far it advanced. A lead screw nut, a jar lid, a vice. axisAt (a click on axisSolid, or on the part itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); click the screw's face or the nut's bore."; useWhen "Use it to couple a part that turns and advances along an axis by a fixed pitch per turn, like a screw."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Length offset;
  }
  configuration {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter Angle angle domain [-36000 deg,36000 deg] default 0 deg;
    parameter Length pitch default 2 mm;
    parameter String hand domain ["right", "left"] default "right";
    parameter Angle angleMin domain [-36000 deg,36000 deg] default -3600 deg;
    parameter Angle angleMax domain [-36000 deg,36000 deg] default 3600 deg;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation screwJoint;
  }
}
