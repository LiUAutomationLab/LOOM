MT Pulley {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A pulley on an axis line: for a V belt by its datum diameter (groove of ISO 4183), for a toothed belt by its number of teeth (drawn without them), or flat by its diameter. width 0 takes the standard width of the groove, 16 mm for toothed and 25 mm for flat. A V pulley under the least datum diameter of its belt is reported."; useWhen "Use it for the wheels of a belt; then put the belt round them with BeltDrive."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
  }
  parameters {
    parameter String kind domain ["SPZ", "SPA", "SPB", "SPC", "T2.5", "T5", "T10", "flat"] default "SPZ";
    parameter Length diameter domain [0.001 m,5 m] default 100 mm;
    parameter Integer teeth domain [10,300] default 20;
    parameter Length width domain [0 m,2 m] default 0 m;
    parameter Length bore domain [0 m,5 m] default 0 m;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation pulley;
  }
}
