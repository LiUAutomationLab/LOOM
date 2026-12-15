MT Ladder {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A fixed ladder: click where it stands and give the height of the landing. Side rails run on above the landing, the rungs are spaced evenly so the last one is level with it, and flat brackets reach to the wall. Every piece is a frame member with its own line in the cut list. Rungs too far apart, a ladder too narrow or too near the wall are told, with the rule (EN ISO 14122-4). Cage puts hoops and straps round the climber. A ladder over 3 m without one is told, and one over 10 m, where a cage is not enough. Rungs are checked with 1.5 kN in the middle (a number that is not confirmed from the rule) and the side rails with 3 kN along each: a hand calculation, without the fixings, the welds and the cage."; useWhen "Use it for a steel ladder on a wall, a tank or a machine."; }
  outputs {
    value Point at source parameters.at optional;
    output List<Solid> members;
    output Integer rungs;
    output Length spacing;
    output Real utilisation;
  }
  parameters {
    parameter Point at optional;
    parameter Angle direction domain [-360 deg,360 deg] default 0 deg;
    parameter Length height domain [0.5 m,30 m] default 3 m;
    parameter Length width domain [0.2 m,1 m] default 0.45 m;
    parameter Length rungPitch domain [0.15 m,0.5 m] default 280 mm;
    parameter Length above domain [0 m,2 m] default 1.1 m;
    parameter Length wallGap domain [0 m,1 m] default 200 mm;
    parameter String stileSize domain specNames("frame_profiles") default "RHS 50x30x3";
    parameter String rungSize domain specNames("frame_profiles") default "CHS 26.9x2.6";
    parameter Boolean cage default false;
    parameter Length cageStart domain [1 m,10 m] default 2.2 m;
    parameter String material default "Steel";
    parameter Real yieldStrength domain [0,3000] default 0;
    parameter Real safetyFactor domain [1,10] default 1.5;
    parameter String colour default "";
  }
  steps {
    operation ladder;
  }
}
