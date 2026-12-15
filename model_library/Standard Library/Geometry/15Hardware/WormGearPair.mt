MT WormGearPair {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A worm on the axis line and the wheel it turns, square to it, at the right centre distance. angle turns the worm; the wheel follows by the starts of the worm over the teeth of the wheel. Simplified wheel: helical teeth without a throat, so the two touch near the middle only."; useWhen "Use it for a large reduction between two shafts that pass each other at 90 degrees."; }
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
    parameter Integer starts domain [1,6] default 1;
    parameter Integer teeth domain [17,400] default 30;
    parameter Length wormDiameter domain [0 m,10 m] default 0 m;
    parameter Length wormLength domain [0 m,10 m] default 0 m;
    parameter Length width domain [0.00001 m,10 m] default 14 mm;
    parameter Length wormBore domain [0 m,10 m] default 0 m;
    parameter Length bore domain [0 m,10 m] default 0 m;
    parameter Angle pressureAngle domain [10 deg,35 deg] default 20 deg;
    parameter Boolean leftHand default false;
    parameter Angle toward default 0 deg;
    parameter Length backlash domain [0 m,0.1 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation wormGear;
  }
}
