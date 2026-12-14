MT PipeClose {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The route that closes a gap between two ports with a joggle. startPort and endPort are Ports: the pipe leaves the first along its direction, crosses on the common perpendicular of the two port lines (one corner if the lines meet, none if the ports are in line) and arrives along the second. radius, standard, size and the stubs work as in Pipe route. Outputs the route numbers and jog, the length of the cross leg. If the ports are too close for the stubs and bends, the message says which leg is too short."; useWhen "Use it to close a gap between two ports with a joggle, for a standard route between ports use PipeRoute."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Route route;
    output Length length;
    output Integer bendCount;
    output Length minBendRadius;
    output Length endGap;
    output Length radius;
    output Length jog;
  }
  configuration {
    parameter Port startPort required;
    parameter Port endPort required;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter Length startStub domain [0 m,5 m] default 0 m;
    parameter Length endStub domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
  }
  algorithm {
    operation pipeClose;
  }
}
