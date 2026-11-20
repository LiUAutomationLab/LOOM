MT FuselageWithStringer {
  descriptor { usage Template; }
  naturalLanguage { summary "One stringer from the nose to the tail of the saved SimpleFuselage, at an angle around the X axis. It reads the fuselage's section lists, so it follows the skin through the nose and the tail. The fuselage is retained as a hidden public reference."; }
  methodSignature {
    input Angle angle source configuration.angle;
    input Length depth source configuration.depth;
    input Length width source configuration.width;
    output Solid fuselage source algorithm.fuselage.solid;
    output Solid stringer source algorithm.stringer.solid;
  }
  configuration {
    parameter Angle angle domain [0 deg, 360 deg] default 90 deg;
    parameter Length depth domain [0.001 m, 1 m] default 0.05 m;
    parameter Length width domain [0.001 m, 1 m] default 0.03 m;
  }
  algorithm {
    module SimpleFuselage.SimpleFuselage fuselage;
    module SimpleFuselage.library.Stringer stringer;
    stringer.positions = fuselage.positions;
    stringer.radii = fuselage.radii;
    stringer.heights = fuselage.heights;
    stringer.angle = inputs.angle;
    stringer.depth = inputs.depth;
    stringer.width = inputs.width;
    fuselage.visibility = false;
    stringer.visibility = true;
    outputs.fuselage.visibility = false;
  }
}
