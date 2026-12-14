MT Slot {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal slot: one opening cut through the base flange, centred on the point at (put it on the base sheet). shape slot is a stadium (rounded ends) slotLength long and slotWidth wide, rect a plain rectangle, round a hole slotWidth across. It runs along the base plane's first axis turned by angle. Cut matching slots in a mating sheet for Tab to fit through, or use it for self-locating joints."; useWhen "Cut a single slot-shaped opening through the base flange at a specific point; for a grid of openings use Vent."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length slotLength domain [0.0001 m,10 m] default 0.02 m;
    parameter Length slotWidth domain [0.0001 m,10 m] default 0.004 m;
    parameter String shape domain ["slot", "rect", "round"] default "slot";
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation sheetSlot;
  }
}
