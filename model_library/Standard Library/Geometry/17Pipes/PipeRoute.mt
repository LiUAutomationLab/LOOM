MT PipeRoute {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The route of a pipe, tube or cable between two ports. startPort and endPort are Ports (Port in or Port gives one): the route leaves the first along its direction for at least its stub (and a bend radius), passes the waypoints in via in order, and arrives at the second along the way a run leaves that port. radius is the bend radius at every corner (0 takes the minimum of the standard and size). standard and size (for example EN 10255 medium, DN50) take the radius from the spec pack. Outputs: curve (the polyline, for Pipe run or Cable run), length (developed, with the bends as arcs), bendCount, minBendRadius, endGap (how far the route's last point is from the end port: zero for a route made between ports, so it is the route check that finds runs built from hand-placed points) and radius. A route that cannot be made, two bends too close together or a doubling back, is refused with the numbers."; useWhen "Use it to define the path between two ports, adding via points and setting the bend radius before creating the physical pipe."; }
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
    parameter Port startPort required;
    parameter Port endPort required;
    parameter List<Point> via default [];
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter Length startStub domain [0 m,5 m] default 0 m;
    parameter Length endStub domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
  }
  algorithm {
    operation pipeRoute;
  }
}
