MT RolledWall {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal rolled wall: a cylinder of sheet of inner radius radius, height high, with a slit gap wide down its +x side, standing on a point along +z. A flat pattern is not made yet."; useWhen "Use it to create a cylindrical sheet-metal wall with a slit gap, standing on a point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point at required;
    parameter Length radius domain [0.001 m,10 m] default 0.02 m;
    parameter Length height domain [0.001 m,10 m] default 0.03 m;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Length gap domain [0 m,0.05 m] default 0 m;
    parameter Real kFactor domain [0,1] default 0.44;
  }
  algorithm {
    operation sheetRolledWall;
  }
}
