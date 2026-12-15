MT RingGroove {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A retaining ring in its groove: click the round face of a shaft or of a bore. The groove diameter and width and the ring come from DIN 471 (shaft) or DIN 472 (bore) for the diameter clicked. The groove is centred on the click, or position away from the nearer end. The part comes back with the groove; the ring is a part of its own."; useWhen "Use it to hold a bearing or wheel on a shaft or in a housing."; }
  outputs {
    output Solid solid;
    output Solid ring;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length position domain [0 m,10 m] default 0 m;
    parameter String material default "Steel";
  }
  steps {
    operation ringGroove;
  }
}
