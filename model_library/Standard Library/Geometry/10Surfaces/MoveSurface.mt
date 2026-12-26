MT MoveSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Moves a surface: scaled by scale about the point about (the origin without one), then turned by angle about axis, then shifted by dx, dy, dz. The result is the moved surface; the original stays where it is, so using it once gives a copy."; useWhen "Use it to place, turn, scale or copy a surface; for the other half of a symmetric shape use MirrorSurface, for a solid use MoveCopy."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Surface surface required;
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
    parameter Line axis optional;
    parameter Angle angle default 0 deg;
    parameter Real scale domain [0.001,1000] default 1;
    parameter Point about optional;
  }
  steps {
    operation moveSurface;
  }
}
