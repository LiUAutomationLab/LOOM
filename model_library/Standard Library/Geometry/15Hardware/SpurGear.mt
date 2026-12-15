MT SpurGear {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A spur gear with true involute teeth (ISO 53 profile): module times teeth is its pitch diameter. It stands on the axis line, or on the rim or round face clicked. shift moves the tooth profile out. Too few teeth without a shift, or a module outside ISO 54, is reported. No fillet is drawn at the foot of the teeth."; useWhen "Use it for one gear; take Gear pair for two that mesh."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
  }
  parameters {
    parameter Length gearModule domain [0.00001 m,10 m] default 2 mm;
    parameter Integer teeth domain [6,400] default 20;
    parameter Angle pressureAngle domain [10 deg,35 deg] default 20 deg;
    parameter Length width domain [0.00001 m,10 m] default 10 mm;
    parameter Length bore domain [0 m,10 m] default 0 m;
    parameter Real shift domain [-1,1.5] default 0;
    parameter Length backlash domain [0 m,0.1 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation spurGear;
  }
}
