MT CursorRoute {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The route a cursor walked: it leaves the port the cursor started on, passes every corner the cursor went to, and ends on endPort, with the stubs, bend radius and pipe size (standard and size) of Pipe route. Outputs the same curve, route, length, bend count, minimum bend radius and end gap."; useWhen "Use it to define a pipe route by recording the cursor's path from a start port to an end port."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Route route;
    output Length length;
    output Integer bendCount;
    output Length minBendRadius;
    output Length endGap;
    output Length radius;
  }
  configuration {
    parameter Cursor cursor required;
    parameter Port endPort required;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter Length startStub domain [0 m,5 m] default 0 m;
    parameter Length endStub domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
  }
  algorithm {
    operation cursorRoute;
  }
}
