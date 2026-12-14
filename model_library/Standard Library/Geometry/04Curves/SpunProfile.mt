MT SpunProfile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The outline a solid sweeps when it spins about an axis, drawn on a plane through the axis on one side of it: for each station along the axis, the furthest the solid reaches from it. Revolve it to get the envelope of a turned part; radius is the largest reach. axisAt (a click on axisSolid, or on the solid itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it)."; useWhen "Extract the radial outline of a solid of revolution to define its shape profile along a specific axis."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length radius;
  }
  configuration {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter Plane plane required;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Integer stations domain [8,2000] default 200;
  }
  algorithm {
    operation spunProfile;
  }
}
