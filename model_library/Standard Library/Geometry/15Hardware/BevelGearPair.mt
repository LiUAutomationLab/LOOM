MT BevelGearPair {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Two straight bevel gears that mesh, for shafts that cross. The axis line is the first gear's: it starts where the two axes meet, and both gears stand out from there. The cones follow from the numbers of teeth and the angle between the shafts. angle turns the first gear and the second follows. Simplified teeth: involute after Tredgold, straight to the point where the axes meet."; useWhen "Use it to turn a drive round a corner, usually 90 degrees."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output List<Solid> gears;
    output Angle driven;
    output Real ratio;
    output Length coneDistance;
  }
  parameters {
    parameter Length gearModule domain [0.00001 m,10 m] default 2 mm;
    parameter Integer teeth1 domain [6,400] default 20;
    parameter Integer teeth2 domain [6,400] default 40;
    parameter Angle shaftAngle domain [10 deg,170 deg] default 90 deg;
    parameter Length width domain [0.00001 m,10 m] default 12 mm;
    parameter Length bore1 domain [0 m,10 m] default 0 m;
    parameter Length bore2 domain [0 m,10 m] default 0 m;
    parameter Angle pressureAngle domain [10 deg,35 deg] default 20 deg;
    parameter Angle toward default 0 deg;
    parameter Length backlash domain [0 m,0.1 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation bevelGears;
  }
}
