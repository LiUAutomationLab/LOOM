MT PipeFittings {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A route as a fitted pipeline in one module: every straight piece, cut node to node less the elbows' take-out, and every elbow, as a list of parts, each a line of the bill of materials (the elbows by part number, the straights in the cut list and cut plan). The bends are read from the route (bendCount 0); route, outsideDiameter, wall, radius, standard, size, material and line work as in Pipe run. A straight longer than longest is cut to the length of pipe you buy, joined by a butt weld or a coupling (0 takes it from the Line class of the route). A pipe that is cold-bent in one piece is Pipe run; a pipeline of welded fittings is this."; useWhen "Use it to generate the full list of straight pieces and elbows for a route, ready for the bill of materials."; }
  outputs {
    output List<Solid> pieces;
  }
  parameters {
    parameter Curve route required;
    parameter Integer bendCount domain [0,512] default 0;
    parameter Length outsideDiameter domain [0 m,1 m] default 0 m;
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String line default "";
    parameter Length longest domain [0 m,100 m] default 0 m;
    parameter String join domain ["", "butt weld", "coupling"] default "";
  }
  steps {
    operation pipeFittings;
  }
}
