MT GearPair {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Two spur gears that mesh: the first on the axis line, the second beside it at the right centre distance (longer when the profiles are shifted). angle turns the first and the second follows the other way by the ratio of the teeth. The distance, the ratio and the angle of the second come out as values."; useWhen "Use it to lay out a gear stage."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output List<Solid> gears;
    output Length distance;
    output Angle driven;
    output Real ratio;
  }
  parameters {
    parameter Length gearModule domain [0.00001 m,10 m] default 2 mm;
    parameter Integer teeth1 domain [6,400] default 20;
    parameter Integer teeth2 domain [6,400] default 40;
    parameter Angle pressureAngle domain [10 deg,35 deg] default 20 deg;
    parameter Length width domain [0.00001 m,10 m] default 10 mm;
    parameter Length bore1 domain [0 m,10 m] default 0 m;
    parameter Length bore2 domain [0 m,10 m] default 0 m;
    parameter Real shift1 domain [-1,1.5] default 0;
    parameter Real shift2 domain [-1,1.5] default 0;
    parameter Angle toward default 0 deg;
    parameter Length backlash domain [0 m,0.1 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation gearPair;
  }
}
