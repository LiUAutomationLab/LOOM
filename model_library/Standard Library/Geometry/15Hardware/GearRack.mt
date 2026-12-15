MT GearRack {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A straight rack that a spur gear of the same module runs on. The axis line is the direction of its width, with its start on the pitch line at the middle of the first tooth; angle turns the rack about it. The gear axis stands half a pitch diameter above the pitch line."; useWhen "Use it with Spur gear to turn a rotation into a straight movement."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
  }
  parameters {
    parameter Length gearModule domain [0.00001 m,10 m] default 2 mm;
    parameter Integer teeth domain [2,500] default 10;
    parameter Angle pressureAngle domain [10 deg,35 deg] default 20 deg;
    parameter Length width domain [0.00001 m,10 m] default 10 mm;
    parameter Length back domain [0 m,10 m] default 0 m;
    parameter Length backlash domain [0 m,0.1 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation gearRack;
  }
}
