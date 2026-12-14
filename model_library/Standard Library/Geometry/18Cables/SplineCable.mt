MT SplineCable {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A cable on a smooth curve between two ports. startPort and endPort are Ports (Port in or Port gives one): the cable leaves the first along its direction and arrives at the second along the way it leaves that port, through the waypoints in via, as a cubic spline with a round section. cableType, motion (static or dynamic), outsideDiameter, slack, label, color and material work as in Cable run. Outputs: the cable, its length and tightestRadius, the smallest radius of the curve measured along its whole length (not only at the waypoints). The route check fails a curve tighter than the cable type's minimum bend radius; a curve tighter than the cable itself is refused here with the number."; useWhen "Use it to route a cable on a smooth curve between two ports, for a cable on a polyline route use CableRun."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Length length;
    output Length tightestRadius;
  }
  configuration {
    parameter Port startPort required;
    parameter Port endPort required;
    parameter List<Point> via default [];
    parameter String cableType domain specNames("cable_types") default "signal 4x0.25";
    parameter String motion domain ["static", "dynamic"] default "static";
    parameter Length outsideDiameter domain [0 m,0.2 m] default 0 m;
    parameter Length startStub domain [0 m,5 m] default 0 m;
    parameter Length endStub domain [0 m,5 m] default 0 m;
    parameter Length slack domain [0 m,10 m] default 0 m;
    parameter String label default "";
    parameter String color default "";
    parameter String material default "Rubber";
    parameter String colour default "";
  }
  algorithm {
    operation splineCable;
  }
}
