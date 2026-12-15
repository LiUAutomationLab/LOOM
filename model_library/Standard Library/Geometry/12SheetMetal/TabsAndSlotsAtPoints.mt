MT TabsAndSlotsAtPoints {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The tabs or the slots of one part, each at a point, with no other part needed. Tab and slot writes this step when its joint is moved from an assembly into the part files. The points do not follow when the other part changes."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter String kind domain ["tabs", "slots"] default "tabs";
    parameter List<Point> at required;
    parameter Point along required;
    parameter Point out required;
    parameter Length width domain [0.000001 m,1 m] default 10 mm;
    parameter Length thickness domain [0.000001 m,1 m] default 2 mm;
    parameter Length length domain [0.000001 m,1 m] default 2 mm;
    parameter String corners domain ["sharp", "round", "chamfer"] default "sharp";
    parameter Length cornerSize domain [0 m,0.1 m] default 0 m;
    parameter Length slotRelief domain [0 m,0.05 m] default 0 m;
  }
  steps {
    operation tabsAndSlotsAtPoints;
  }
}
