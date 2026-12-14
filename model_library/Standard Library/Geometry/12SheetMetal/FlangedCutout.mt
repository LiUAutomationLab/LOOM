MT FlangedCutout {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal flanged cutout, as CATIA's: the closed profile (any outline of lines, arcs, circles or splines, drawn on a plane over the base) cut through the sheet along the plane's normal, and a flange height long standing round the whole rim of the opening, with a true bend of the sheet's radius (or bendRadius), turned by angle (90 deg is upright). It stands up toward the side the sheet's normal points to; flip turns it the other way. The flat pattern is the blank with a smaller opening: the rim moved in by the flange's developed length."; useWhen "Use it for an opening with a stiffening collar of any shape, for a round one Flanged hole is the quick way."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length height domain [0.0005 m,1 m] default 0.005 m;
    parameter Angle angle domain [1 deg,135 deg] default 90 deg;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter Boolean flip default false;
  }
  algorithm {
    operation sheetFlangedCutout;
  }
}
