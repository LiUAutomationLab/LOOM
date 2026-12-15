MT LivingHinge {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Two plastic parts joined by a thin strip that bends, flat or folded. Draw the parts flat, side by side; the gap between them is the length of the strip. Click the face of fixed that the parts fold toward: the strip lies drop below it. angle 0 is how it is moulded, 180 is shut. The strip bends as an arc that keeps its length. The part shows the gap between the two faces when shut (shutGap) and how much the plastic stretches. The right thickness depends on the plastic: ask its maker."; useWhen "Use it for a lid and a box moulded in one piece."; }
  outputs {
    output Solid solid;
    output Length shutGap;
  }
  parameters {
    parameter Solid fixed required;
    parameter Solid moving required;
    parameter List<Point> at required;
    parameter Length thickness domain [0.05 mm,0.01 m] default 0.3 mm;
    parameter Length drop domain [0 m,0.1 m] default 0 m;
    parameter Length inset domain [0 m,1 m] default 0 m;
    parameter Angle angle domain [0 deg,180 deg] default 0 deg;
  }
  steps {
    operation livingHinge;
  }
}
