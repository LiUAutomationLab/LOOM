MT ChainSprocket {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A sprocket for a roller chain by the ISO 606 number of the chain and its number of teeth: the pitch diameter, the seats for the rollers, the tips and the tooth width follow. It stands on the axis line, or on the rim or round face clicked. Under 17 teeth is reported."; useWhen "Use it for the wheels of a chain; then put the chain round them with BeltDrive. Sprocket is a plain toothed wheel without a standard."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
  }
  parameters {
    parameter String chain domain ["05B", "06B", "08B", "10B", "12B", "16B"] default "08B";
    parameter Integer teeth domain [9,150] default 17;
    parameter Length bore domain [0 m,5 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation chainSprocket;
  }
}
