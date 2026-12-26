MT IsoCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The iso-parametric curve across the face of a solid or a surface (give one of the two) nearest a point: direction u holds the face's u parameter (the curve runs in v), v the other way; fraction 0 to 1 is where across the face. Use it to read how a surface is laid out, or as a guide curve on it."; useWhen "Pick it to draw a straight line across a face at a specific distance from one edge."; }
  outputs {
    output Curve curve;
    output Length length;
  }
  parameters {
    parameter Solid solid optional;
    parameter Surface surface optional;
    parameter Point at required;
    parameter String direction default "u";
    parameter Real fraction domain [0,1] default 0.5;
  }
  steps {
    operation isoCurve;
  }
}
