MT PipeFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A weld-neck flange on the end of a pipe. at is the pipe's end, a point that carries a direction: the way the pipe runs into the flange (Port in gives one). The neck takes the pipe's size (standard and size, or outsideDiameter and wall); flangeSize is the nominal size of the disc, with its bolt circle and holes from the flange table (EN 1092-1 PN16 sizes DN15 to DN100: approximate, confirm against the standard). The solid has two ports: pipe, where the run is welded on, and face, the raised face, of kind flange with the standard and size, for mating with another flange."; useWhen "Attach a weld-neck flange to a pipe end to connect it to a mating flange or equipment."; }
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
    parameter String flangeSize domain ["DN15", "DN20", "DN25", "DN32", "DN40", "DN50", "DN65", "DN80", "DN100"] default "DN50";
  }
  algorithm {
    operation pipeFlange;
  }
}
