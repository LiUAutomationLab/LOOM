MT ScaleSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Scales a solid about a point, by one factor or a different factor along X, Y and Z."; useWhen "Use it to resize a solid by a factor about a point, applying different scales along X, Y, and Z axes."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Real factor domain [0.001,1000] default 1;
    parameter Real factorX domain [0.001,1000] default 1;
    parameter Real factorY domain [0.001,1000] default 1;
    parameter Real factorZ domain [0.001,1000] default 1;
    parameter List<Point> about default [];
  }
  algorithm {
    operation scaleSolid;
  }
}
