MT PipeReducer {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A concentric reducer from the pipe's size down to smallDiameter (wall smallWall, 0 means the same wall): a cone shell three times the difference of the diameters long (at least the larger diameter) unless length says otherwise. at is the large end, a point that carries a direction: the way the pipe runs into the reducer. Ports large and small, so the next run connects to the small end with Port in. A reducer to a larger size is refused."; useWhen "Use it to connect two pipes of different diameters with a concentric cone, for a straight run use PipeRun."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point at required;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
    parameter Length outsideDiameter domain [0 m,1 m] default 0 m;
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Length smallDiameter domain [0.001 m,1 m] default 0.0337 m;
    parameter Length smallWall domain [0 m,0.1 m] default 0 m;
    parameter Length length domain [0 m,5 m] default 0 m;
  }
  algorithm {
    operation pipeReducer;
  }
}
