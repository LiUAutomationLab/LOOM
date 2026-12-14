MT PipeRun {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A tube or pipe laid on a route (from Pipe route, or any polyline): a hollow wall of the given outsideDiameter and wall (wall 0 takes the wall from standard and size, and without them makes a rod), true circular bends of radius at every corner or radii, one per corner, and the data a maker needs: the cut (developed) length, the bend table (length, rotation, angle per bend), the line tag in line, the stock name. kind is pipe, tube or hose. minBendRadius (default the outside diameter) is the rule the route check tests the bends against, minStraightRatio the shortest straight between bends in outside diameters, and clampLength the straight a bender needs at each end. The run is one solid and a record the route check reads: it finds a run end that lies near a port but not on it (not connected), a bend tighter than the rule, a straight too short, a second bend radius (a second die) and a clash. standard and size (for example EN 10255 medium, DN50) fill outsideDiameter, wall, radius and minBendRadius from the spec pack where those are 0."; useWhen "Use it to create a single solid pipe along a route; for a list of separate pieces use PipeFittings."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve route required;
    parameter Length outsideDiameter domain [0 m,1 m] default 0 m;
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter List<Length> radii default [];
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String line default "";
    parameter String kind domain ["pipe", "tube", "hose"] default "pipe";
    parameter Length minBendRadius domain [0 m,5 m] default 0 m;
    parameter Real minStraightRatio domain [0,50] default 0;
    parameter Length clampLength domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
  }
  algorithm {
    operation pipeRun;
  }
}
