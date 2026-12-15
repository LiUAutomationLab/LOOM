MT AsBuiltJoint {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "As-built joint: the part stays where it is drawn and is given the motion of a joint about or along the line axis, so a mechanism already assembled in place can be moved without re-mating it. kind revolute turns the part about the axis line by angle, within the stops angleMin and angleMax; kind slider slides it along the axis (from its start toward its end) by offset, within offsetMin and offsetMax. At 0 nothing moves. A value outside its stops is an error that names the limit; Drive joints gives the angle or offset a slider that stops there. kind rigid keeps the part where it is with no motion; cylindrical turns it by angle and slides it by offset along the same line, each within its stops. axisAt (a click on axisSolid, or on the part itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); a hinge: click the pin hole."; useWhen "Use it to add motion to a part already positioned in place, without re-mating it to a parent."; }
  outputs {
    value Solid solid source parameters.solid;
    value Solid parent source parameters.parent optional;
    value Solid parentRest source parameters.parentRest optional;
    value Line axis source parameters.axis optional;
    value String kind source parameters.kind;
    value Angle angle source parameters.angle;
    value Angle angleMin source parameters.angleMin;
    value Angle angleMax source parameters.angleMax;
    value Length offset source parameters.offset;
    value Length offsetMin source parameters.offsetMin;
    value Length offsetMax source parameters.offsetMax;
    value Solid axisSolid source parameters.axisSolid optional;
    value List<Point> axisAt source parameters.axisAt;
    output Solid solid;
  }
  parameters {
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
  steps {
    operation asBuiltJoint;
  }
}
