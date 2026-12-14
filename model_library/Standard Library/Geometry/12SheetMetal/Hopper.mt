MT Hopper {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal hopper: a transition from a bottomLength x bottomWidth rectangle at the point to a topLength x topWidth rectangle height above it (measured outside), open at both ends, with mitred corners. A flat pattern is not made yet."; useWhen "Use it to create a transition between two different rectangular openings, such as connecting a duct to a different sized port."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point at required;
    parameter Length bottomLength domain [0.001 m,10 m] default 0.04 m;
    parameter Length bottomWidth domain [0.001 m,10 m] default 0.03 m;
    parameter Length topLength domain [0.001 m,10 m] default 0.02 m;
    parameter Length topWidth domain [0.001 m,10 m] default 0.015 m;
    parameter Length height domain [0.001 m,10 m] default 0.02 m;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Real kFactor domain [0,1] default 0.44;
  }
  algorithm {
    operation sheetHopper;
  }
}
