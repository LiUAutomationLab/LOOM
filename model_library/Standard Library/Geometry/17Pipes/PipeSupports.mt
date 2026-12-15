MT PipeSupports {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Pipe clamps or hangers for the size of the pipe, one at each station along a route: the first at start, then every pitch. pitch 0 takes the distance ASME B31.1 suggests for a steel pipe full of water. count 0 fills the route. One that would stand on a bend moves to the straight beside it and says by how much. standoff is the distance from the pipe to its foot or the top of the rod. The shapes are stand-ins: no standard is named for them. They are listed per line."; useWhen "Use it to hold a pipe along its way."; }
  outputs {
    output List<Solid> parts;
    output Integer count;
    output Length pitch;
    output Length longest;
  }
  parameters {
    parameter Curve route required;
    parameter String kind domain ["pipe clamp", "hanger"] default "pipe clamp";
    parameter Length start domain [0 m,10000 m] default 0.3 m;
    parameter Length pitch domain [0 m,100 m] default 0 m;
    parameter Integer count domain [0,512] default 0;
    parameter String standard domain specNames("pipe_sizes", "optional") default "EN 10255 medium";
    parameter String size default "DN50";
    parameter Length standoff domain [0 m,10 m] default 0 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter String material default "Steel";
    parameter String line default "";
  }
  steps {
    operation pipeSupports;
  }
}
