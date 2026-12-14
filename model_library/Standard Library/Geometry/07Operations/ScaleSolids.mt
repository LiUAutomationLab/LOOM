MT ScaleSolids {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Scale selected bodies together, keeping them separate. The uniform factor multiplies the axis factors. About sets the common pivot. Leave it empty to use the centre of the bounding box of all selected bodies."; useWhen "Use it to resize multiple separate bodies by a uniform or per-axis factor, keeping them distinct."; }
  methodSignature {
    values configuration;
    output List<Solid> solids;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter Real factor domain [0.001,1000] default 1;
    parameter Real factorX domain [0.001,1000] default 1;
    parameter Real factorY domain [0.001,1000] default 1;
    parameter Real factorZ domain [0.001,1000] default 1;
    parameter List<Point> about default [];
  }
  algorithm {
    operation scaleSolids;
  }
}
