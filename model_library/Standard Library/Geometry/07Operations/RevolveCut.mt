MT RevolveCut {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts the solid that a closed profile sweeps out when it turns about an axis, by an angle (360 deg is all the way round): a groove, a bore, a turned neck. The profile must stay on one side of the axis. axisAt (a click on axisSolid, or on the solid itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it). Feature scope: scopeAt (a click on each body) cuts only those bodies of a multi-body part and leaves the others as they are; empty cuts every body."; useWhen "Use it to cut a circular groove, bore, or neck by rotating a closed profile around an axis."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Line axis optional;
    parameter Angle angle domain [0.001 deg,360 deg] default 360 deg;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter List<Point> scopeAt default [];
  }
  algorithm {
    operation revolveCut;
  }
}
