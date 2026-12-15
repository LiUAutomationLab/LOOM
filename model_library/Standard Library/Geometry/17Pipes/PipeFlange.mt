MT PipeFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A flange on the end of a pipe, weld neck or slip-on. at is the pipe's end, a point that carries a direction: the way the pipe runs into the flange (Port in gives one). The neck takes the pipe's size (standard and size, or outsideDiameter and wall); flangeStandard is the standard and pressure class (EN 1092-1 PN10 to PN40, ASME B16.5 Class 150 and 300); flangeSize is the nominal size, empty for that of the pipe. Bolt holes straddle the centre lines. Two flanges with gasket and bolts in one step: Flange joint. The solid has two ports: pipe, where the run is welded on, and face, the raised face, of kind flange with the standard and size, for mating with another flange."; useWhen "Attach a flange to a pipe end to connect it to a mating flange or equipment."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Point at required;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
    parameter Length outsideDiameter domain [0 m,1 m] default 0 m;
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String flangeStandard domain specNames("flange_tables", "optional") default "EN 1092-1 PN16";
    parameter String flangeType domain ["weld neck", "slip-on"] default "weld neck";
    parameter String flangeSize domain ["", "DN15", "DN20", "DN25", "DN32", "DN40", "DN50", "DN65", "DN80", "DN100", "DN125", "DN150", "DN200", "DN250", "DN300", "NPS 1/2", "NPS 3/4", "NPS 1", "NPS 1-1/4", "NPS 1-1/2", "NPS 2", "NPS 2-1/2", "NPS 3", "NPS 4", "NPS 5", "NPS 6", "NPS 8", "NPS 10", "NPS 12"] default "";
  }
  steps {
    operation pipeFlange;
  }
}
