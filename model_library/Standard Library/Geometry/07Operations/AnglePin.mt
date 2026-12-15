MT AnglePin {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The slanted pin that draws a side core out while the mould opens. Click the side core that Side core made, the mould half that moves away with the pin, the other half, and the parting plane. The pin goes in at angle, through the side core and into a hole in the other half. The side core gets a slanted hole with clearance, and tells how far the mould opens until it is clear. travel 0 is the least travel and 2 mm more. The side core must reach the parting plane, or it cannot stay behind. No head, locking block or spring is made."; useWhen "Use it after Side core, when the mould itself must move the side core."; }
  outputs {
    output Solid half;
    output Solid other;
    output Solid slider;
    output Solid pin;
  }
  parameters {
    parameter Solid slider required;
    parameter Solid half required;
    parameter Solid other required;
    parameter Plane plane required;
    parameter Angle angle domain [5 deg,25 deg] default 18 deg;
    parameter Length diameter domain [0.001 m,0.2 m] default 8 mm;
    parameter Length travel domain [0 m,1 m] default 0 mm;
    parameter Length clearance domain [0 m,0.01 m] default 0.5 mm;
  }
  steps {
    operation anglePin;
  }
}
