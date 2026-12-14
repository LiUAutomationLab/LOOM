MT AsBuiltJoint {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "As-built joint: the part stays where it is drawn and is given the motion of a joint about or along the line axis, so a mechanism already assembled in place can be moved without re-mating it. kind revolute turns the part about the axis line by angle, within the stops angleMin and angleMax; kind slider slides it along the axis (from its start toward its end) by offset, within offsetMin and offsetMax. At 0 nothing moves. A value outside its stops is an error that names the limit; Drive joints gives the angle or offset a slider that stops there. kind rigid keeps the part where it is with no motion; cylindrical turns it by angle and slides it by offset along the same line, each within its stops. axisAt (a click on axisSolid, or on the part itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); a hinge: click the pin hole."; useWhen "Use it to add motion to a part already positioned in place, without re-mating it to a parent."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Solid parent source configuration.parent optional;
    value Solid parentRest source configuration.parentRest optional;
    value Line axis source configuration.axis optional;
    value String kind source configuration.kind;
    value Angle angle source configuration.angle;
    value Angle angleMin source configuration.angleMin;
    value Angle angleMax source configuration.angleMax;
    value Length offset source configuration.offset;
    value Length offsetMin source configuration.offsetMin;
    value Length offsetMax source configuration.offsetMax;
    value Solid axisSolid source configuration.axisSolid optional;
    value List<Point> axisAt source configuration.axisAt;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Solid parent optional;
    parameter Solid parentRest optional;
    parameter Line axis optional;
    parameter String kind domain ["revolute", "slider", "rigid", "cylindrical"] default "revolute";
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Angle angleMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle angleMax domain [-360 deg,360 deg] default 360 deg;
    parameter Length offset default 0 m;
    parameter Length offsetMin default -1000 m;
    parameter Length offsetMax default 1000 m;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation asBuiltJoint;
  }
}
