MT FairedCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A fair line between two points in a plane, the shape a thin flexible batten takes when its ends leave at the given angles to the chord (the same angle at both ends: an arch; opposite angles: an S) (hull lines, fuselage lines, sheer lines). style minimal keeps the change of curvature as small as possible, batten the bending; height is the batten thickness."; useWhen "Create a smooth curve between two points where the tangent angles at both ends are specified."; }
  methodSignature {
    values configuration;
    output Curve curve;
  }
  configuration {
    parameter Point startPoint required;
    parameter Point endPoint required;
    parameter Plane plane required;
    parameter Angle startAngle domain [-89 deg,89 deg] default 10 deg;
    parameter Angle endAngle domain [-89 deg,89 deg] default 10 deg;
    parameter Length height domain [0.000001 m,1 m] default 1 mm;
    parameter String style domain ["minimal", "batten"] default "minimal";
  }
  algorithm {
    operation fairedCurve;
  }
}
