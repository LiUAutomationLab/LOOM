MT PipeInline {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Any part with two ports, set in a pipe: a meter, a strainer, a valve from its maker. The part is turned onto the line, the pipe is cut to its length and joined: with a flange, a gasket and bolts on each side when its ports are flanges, with a butt weld when they are pipe ends. The part needs two ports in line that face opposite ways (Port on part adds them). what says how it is listed. Hide the part where it was drawn: parts holds it in its place."; useWhen "Use it to put a part you have into a run."; }
  outputs {
    output List<Solid> parts;
    output List<Solid> header;
    output Length length;
  }
  parameters {
    parameter Curve route required;
    parameter Length distance domain [0 m,10000 m] default 0.5 m;
    parameter Solid part required;
    parameter String inlet default "";
    parameter String outlet default "";
    parameter String what domain ["valve", "instrument", "other"] default "instrument";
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
    operation pipeInline;
  }
}
