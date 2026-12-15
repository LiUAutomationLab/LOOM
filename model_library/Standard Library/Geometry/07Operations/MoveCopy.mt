MT MoveCopy {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Move or copy a solid in one step: turned by angle about axis (when an axis is given), then shifted by dx, dy, dz. With copy on, the original stays and the result holds both (a multi-body part); count is how many copies, each moved again from the last, so one step makes a row or a ring. Without drawing an axis line: about X, Y or Z turns it about that world axis through pivot (a point; the origin when empty); aboutAt (a pick on aboutSolid) turns it about a round face's or an edge's axis, or about a flat face's normal through the pick. matrix (12 numbers: 3 rows of 4, the turn and then the shift in metres; or 16 for a 4 x 4) gives the move straight and replaces the turn and shift. solids moves more bodies the same way; the result holds them all as one multi-body part."; useWhen "Use it to rotate a solid about an axis and shift it by dx, dy, dz in one step."; }
  outputs {
    value Solid solid source parameters.solid;
    value Length dx source parameters.dx;
    value Length dy source parameters.dy;
    value Length dz source parameters.dz;
    value Line axis source parameters.axis optional;
    value Angle angle source parameters.angle;
    value Boolean copy source parameters.copy;
    value Integer count source parameters.count;
    value String about source parameters.about;
    value List<Point> pivot source parameters.pivot;
    value Solid aboutSolid source parameters.aboutSolid optional;
    value List<Point> aboutAt source parameters.aboutAt;
    value List<Real> matrix source parameters.matrix;
    value List<Solid> solids source parameters.solids;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
    parameter Line axis optional;
    parameter Angle angle default 0 deg;
    parameter Boolean copy default false;
    parameter Integer count domain [1,512] default 1;
    parameter String about domain ["line", "X", "Y", "Z"] default "line";
    parameter List<Point> pivot default [];
    parameter Solid aboutSolid optional;
    parameter List<Point> aboutAt default [];
    parameter List<Real> matrix default [];
    parameter List<Solid> solids default [];
  }
  steps {
    operation moveCopy;
  }
}
