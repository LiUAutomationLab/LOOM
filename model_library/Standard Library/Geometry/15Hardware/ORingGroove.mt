MT ORingGroove {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "An O-ring (ISO 3601-1) in its groove: click a round face of a shaft or a bore, or a flat face for a face seal round the click. squeeze is how much of the section is pressed flat, fill how much of the groove the ring takes; the depth and width follow from them. The ring is drawn before it is pressed, so it stands out of the groove by the squeeze. A ring stretched too far is reported."; useWhen "Use it to seal a piston, a rod or a flange."; }
  outputs {
    output Solid solid;
    output Solid ring;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String size default "114";
    parameter Real squeeze domain [0.03,0.4] default 0.2;
    parameter Real fill domain [0.4,0.95] default 0.75;
    parameter Length position domain [0 m,10 m] default 0 m;
    parameter String material default "Rubber";
  }
  steps {
    operation oringGroove;
  }
}
