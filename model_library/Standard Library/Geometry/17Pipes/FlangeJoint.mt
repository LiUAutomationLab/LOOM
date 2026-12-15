MT FlangeJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Two flanges, a gasket and the bolts in a pipe, in one step. The size and pressure class come from the flange table (EN 1092-1 PN10 to PN40, ASME B16.5 Class 150 and 300), the flange size from the pipe, the bolts and their length from the flange and the gasket. The pipe in header is cut for them: show the header output in its place. joint to a flange puts one flange, gasket and bolts on the end of the route, to meet the flange of a pump or tank there (matingThickness is the thickness of that flange); blind end closes the end with a blind flange. Bolt holes straddle the centre lines. The gasket is a flat ring inside the bolts."; useWhen "Use it where a line must come apart, or where it meets a flange."; }
  outputs {
    output List<Solid> parts;
    output List<Solid> header;
    output Length length;
    output String bolts;
  }
  parameters {
    parameter Curve route required;
    parameter Length distance domain [0 m,10000 m] default 0.5 m;
    parameter String joint domain ["pipe to pipe", "to a flange", "blind end"] default "pipe to pipe";
    parameter String standard domain specNames("pipe_sizes", "optional") default "EN 10255 medium";
    parameter String size default "DN50";
    parameter String flangeStandard domain specNames("flange_tables", "optional") default "EN 1092-1 PN16";
    parameter String flangeType domain ["weld neck", "slip-on"] default "weld neck";
    parameter String gasket default "EPDM";
    parameter Length gasketThickness domain [0 m,0.05 m] default 0 m;
    parameter String grade default "";
    parameter Length matingThickness domain [0 m,0.5 m] default 0 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter String material default "Steel";
    parameter List<Solid> header default [];
  }
  steps {
    operation flangeJoint;
  }
}
