MT RotateSolid {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Rotates a solid about an axis line by an angle (right-hand rule along the axis direction). Material is kept. axisAt (a click on axisSolid, or on the solid itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it)."; useWhen "Use it to rotate a single solid about a specific axis line by a set angle, without moving it or creating copies."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter Angle angle domain [-360 deg,360 deg] default 90 deg;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation rotateSolid;
  }
}
