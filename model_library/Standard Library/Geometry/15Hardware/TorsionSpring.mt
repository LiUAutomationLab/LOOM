MT TorsionSpring {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A torsion spring: close turns with a straight leg at each end. turn winds it up: the coil gets narrower and the moment grows. Its rate per degree and moment are worked out for steel spring wire (EN 13906-3) and go to the parts list."; useWhen "Use it for a spring that turns a lever, lid or clip back."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
    output Real rate;
    output Real moment;
  }
  parameters {
    parameter Length wire domain [0.00001 m,10 m] default 2 mm;
    parameter Length diameter domain [0.00001 m,10 m] default 20 mm;
    parameter Real turns domain [1,500] default 5;
    parameter Length leg domain [0.00001 m,10 m] default 25 mm;
    parameter Angle turn domain [0 deg,3600 deg] default 0 deg;
    parameter Boolean leftHand default false;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation torsionSpring;
  }
}
