MT PipeCap {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "An end cap that closes a pipe: a short stub of the pipe's size closed by a plate one and a half walls thick. at is the pipe's end, a point that carries a direction: the way the pipe runs into the cap. The size comes from standard and size, or outsideDiameter and wall. One port, pipe, where the run is welded on."; useWhen "Use it to close a pipe end with a plate one and a half walls thick, for a flanged end use PipeFlange."; }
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
  }
  algorithm {
    operation pipeCap;
  }
}
