MT StairFlight {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A straight steel stair: click the middle of its foot and give the height it climbs. Flights 2 puts a landing on four legs half way, and the second flight runs straight on, to a side or back. The risers are all alike and never higher than asked, the going follows from two risers and a going of 630 mm, and two plate stringers carry flat treads. Every plate is in the cut list with its blank. A stair too steep, too narrow or with steps that are hard to walk is told, with the rule (EN ISO 14122-3). Put Handrail along the noses for the rails. Treads are checked with 1.5 kN on one spot and at most 1/300 of their span or 6 mm of bend, stringers with 5 kN per square metre: a hand calculation, without the landing, the welds and the fixings."; useWhen "Use it for a steel stair to a platform."; }
  outputs {
    value Point at source parameters.at optional;
    output List<Solid> members;
    output Integer risers;
    output Length riserHeight;
    output Length goingUsed;
    output Real utilisation;
  }
  parameters {
    parameter Point at optional;
    parameter Angle direction domain [-360 deg,360 deg] default 0 deg;
    parameter Length height domain [0.3 m,12 m] default 2 m;
    parameter Length width domain [0.3 m,3 m] default 0.8 m;
    parameter Length riser domain [0.1 m,0.3 m] default 190 mm;
    parameter Length going domain [0 m,0.5 m] default 0 mm;
    parameter Length stringerDepth domain [0 m,1 m] default 0 mm;
    parameter Length stringerThickness domain [0.003 m,0.05 m] default 10 mm;
    parameter Length treadThickness domain [0.003 m,0.1 m] default 8 mm;
    parameter Integer flights domain [1,2] default 1;
    parameter String turn domain ["straight on", "left", "right", "back left", "back right"] default "straight on";
    parameter Length landing domain [0 m,5 m] default 0 mm;
    parameter String material default "Steel";
    parameter Real yieldStrength domain [0,3000] default 0;
    parameter Real safetyFactor domain [1,10] default 1.5;
    parameter String colour default "";
  }
  steps {
    operation stairFlight;
  }
}
