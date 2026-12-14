MT RevolveSurface {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A surface made by turning an open curve (a polyline, a spline, a section line) about an axis by an angle: a lamp shade, a nozzle wall, a dome skin. It is a surface, not a solid; thicken it with ThickenSurface or close it with StitchSurfaces. extent one side turns it angle from where it is; symmetric turns it angle in all, half each way; two sides turns it angle one way and angle2 the other. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it)."; useWhen "Use it to create a surface by rotating a profile curve around an axis, for a lamp shade or dome skin."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Curve profile required;
    parameter Line axis optional;
    parameter Angle angle domain [0.001 deg,360 deg] default 360 deg;
    parameter String extent domain ["one side", "symmetric", "two sides"] default "one side";
    parameter Angle angle2 domain [0 deg,360 deg] default 0 deg;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation revolveSurface;
  }
}
