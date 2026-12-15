MT PipeValve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A flanged valve in a pipe at a distance along the route: the pipe is cut for it and gets a flange, a gasket and bolts on each side. The length between its faces comes from EN 558 or ASME B16.10 for its size and class; faceToFace types it from the maker. A butterfly valve is held between the two flanges by one set of long bolts. Only the length and the flanges are to the standard: body and hand wheel are a stand-in outline. For the real valve from its maker use Part in line."; useWhen "Use it to put a gate, globe, ball, check or butterfly valve in a line."; }
  outputs {
    output List<Solid> parts;
    output List<Solid> header;
    output Length length;
  }
  parameters {
    parameter Curve route required;
    parameter Length distance domain [0 m,10000 m] default 0.5 m;
    parameter String valve domain ["gate", "globe", "ball", "check", "butterfly"] default "gate";
    parameter Length faceToFace domain [0 m,5 m] default 0 m;
    parameter String tag default "";
    parameter String standard domain specNames("pipe_sizes", "optional") default "EN 10255 medium";
    parameter String size default "DN50";
    parameter String flangeStandard domain specNames("flange_tables", "optional") default "EN 1092-1 PN16";
    parameter String flangeType domain ["weld neck", "slip-on"] default "weld neck";
    parameter String gasket default "EPDM";
    parameter Length gasketThickness domain [0 m,0.05 m] default 0 m;
    parameter String grade default "";
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Boolean flip default false;
    parameter String material default "Steel";
    parameter List<Solid> header default [];
  }
  steps {
    operation pipeValve;
  }
}
