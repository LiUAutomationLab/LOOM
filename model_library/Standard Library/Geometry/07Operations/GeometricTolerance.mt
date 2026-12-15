MT GeometricTolerance {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A geometric tolerance on faces of a part: how flat, round, square, parallel or well placed a face or hole must be. tolerance is the width or diameter of the zone and datums the letters it is measured from (A, or A(M)). The frame is shown on the model and put on the drawing. The shape stays as it was."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String characteristic domain ["straightness", "flatness", "roundness", "cylindricity", "line profile", "surface profile", "parallelism", "perpendicularity", "angularity", "position", "concentricity", "symmetry", "runout", "total runout"] default "flatness";
    parameter Length tolerance domain [0.0000001 m,1 m] default 0.1 mm;
    parameter String zone domain ["width", "diameter"] default "width";
    parameter String material domain ["none", "M", "L"] default "none";
    parameter List<String> datums default [];
  }
  steps {
    operation geometricTolerance;
  }
}
