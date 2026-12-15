MT PipeSpec {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The class of a line, said once: size, wall, material, elbow, flange, gasket and the length of pipe you buy. Take its route output for every piece of the line (Pipe run, Pipe fittings, Branch, Flange joint, Valve, Supports): they read it, so one change of size changes the whole line. lineClass names a ready class (Specs/pipe_classes.json; a file of that name in User Library/Specs adds yours); what is typed here wins over it. The elbow sets the bend radius of the route: long or short radius of ASME B16.9, or bent pipe of 3 or 5 diameters. What the class sets wins over standard, size, material and flange on the pieces; a wall, bend radius or line tag typed on a piece stays."; useWhen "Use it first on a new line, so that size, material and flange class are chosen in one place."; }
  outputs {
    output Route route;
    output Length length;
    output Integer bendCount;
    output Length radius;
    output Length outsideDiameter;
    output Length wall;
  }
  parameters {
    parameter Curve route required;
    parameter String lineClass domain specNames("pipe_classes", "optional") default "Carbon steel PN16";
    parameter String line default "";
    parameter String size default "DN50";
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter String elbow domain ["", "long radius (1.5D)", "short radius (1D)", "bent 3D", "bent 5D"] default "";
    parameter String material default "";
    parameter String flangeStandard domain specNames("flange_tables", "optional") default "";
    parameter String flangeType domain ["", "weld neck", "slip-on"] default "";
    parameter String gasket default "";
    parameter Length longest domain [0 m,100 m] default 0 m;
    parameter String join domain ["", "butt weld", "coupling"] default "";
  }
  steps {
    operation pipeSpec;
  }
}
