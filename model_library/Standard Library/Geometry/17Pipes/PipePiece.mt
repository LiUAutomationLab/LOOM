MT PipePiece {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "One piece of a fitted route: piece straight is the straight number index (from 0), cut from the end of one bend to the start of the next, so its cut length already allows for the elbows' take-out; piece bend is the elbow number index, a true torus segment of the bend radius. outsideDiameter, wall and radius work as in Pipe run (standard and size fill them). The first straight also carries the route's record, so the route check sees the ends of the whole line. Use Pipe fittings to get every piece of a route in one module."; useWhen "Use it to model a single straight segment of a fitted route, cut to length between two specific bends."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve route required;
    parameter String piece domain ["straight", "bend"] default "straight";
    parameter Integer index domain [0,512] default 0;
    parameter Length outsideDiameter domain [0 m,1 m] default 0 m;
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String line default "";
    parameter Length minBendRadius domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
  }
  algorithm {
    operation pipePiece;
  }
}
