MT BossPair {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A screw boss in each half of a case and the screw that holds them together, from the screw size. Give the two halves as they stand when closed and a point inside: each post runs from the face where the halves meet to its own wall. The screw (ISO 4762) goes through headPart with a clearance hole (ISO 273) and a sunk head, and into threadPart. threadHole 0 is the tap drill for a metric thread; for a screw that forms its own thread, or a brass insert, type the hole its maker gives. seat is the plastic under the head, engagement the least thread (0: twice the screw size); the next standard length is taken. wall is the plastic round the holes."; useWhen "Use it to screw two plastic halves together. For one post on one part use Boss."; }
  outputs {
    output Solid thread;
    output Solid head;
    output Solid screw;
  }
  parameters {
    parameter Solid threadPart required;
    parameter Solid headPart required;
    parameter Point at required;
    parameter String size domain ["M2", "M2.5", "M3", "M4", "M5", "M6"] default "M3";
    parameter Length wall domain [0.1 mm,0.05 m] default 1.5 mm;
    parameter Length seat domain [0.1 mm,0.5 m] default 3 mm;
    parameter Length engagement domain [0 m,0.5 m] default 0 m;
    parameter Length threadHole domain [0 m,0.05 m] default 0 m;
    parameter String material default "Steel";
  }
  steps {
    operation bossPair;
  }
}
