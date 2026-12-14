MT Vent {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal vent: a grid of openings cut through the base flange, centred on the point at (put it on the base sheet). shape slot is a stadium (rounded ends) slotLength long and slotWidth wide, rect a plain rectangle, round a hole slotWidth across. Openings run along the base plane's first axis turned by angle. columns are spaced pitchU along it and rows pitchV across it; a pitch must be more than the opening so neighbours do not overlap. Up to 50 x 50 and 400 openings. outline (points round an area of the base) keeps only the openings that lie inside it with margin to spare; fill covers the whole outline with openings at the pitches (rows and columns are then worked out). A round hole is slotWidth across."; useWhen "Use it to cut a grid of multiple openings through the base flange, rather than a single slot or a hinged louver."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Integer rows domain [1,50] default 3;
    parameter Integer columns domain [1,50] default 4;
    parameter Length pitchU domain [0 m,10 m] default 0.012 m;
    parameter Length pitchV domain [0 m,10 m] default 0.006 m;
    parameter Length slotLength domain [0.0001 m,10 m] default 0.01 m;
    parameter Length slotWidth domain [0.0001 m,10 m] default 0.003 m;
    parameter String shape domain ["slot", "rect", "round"] default "slot";
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter List<Point> outline default [];
    parameter Length margin domain [0 m,1 m] default 0 m;
    parameter Boolean fill default false;
  }
  algorithm {
    operation sheetVent;
  }
}
