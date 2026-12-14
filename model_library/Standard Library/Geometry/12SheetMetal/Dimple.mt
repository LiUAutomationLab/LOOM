MT Dimple {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal forming tool: a conical dimple pressed out of the base flange at the point at (put it on the base sheet), toward the side the base's normal points to. diameter is across the foot where it leaves the sheet, topDiameter across the flat top (0 means 40% of the foot), height how far it stands above the sheet's surface. The cup keeps the sheet's own wall. The flat pattern and DXF show the blank as cut: no hole where the dimple is."; useWhen "Use it to press a single conical dimple into a flat sheet at a specific point, for a line of stiffening use Bead."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length diameter domain [0.0005 m,1 m] default 0.012 m;
    parameter Length height domain [0.0001 m,1 m] default 0.004 m;
    parameter Length topDiameter domain [0 m,1 m] default 0 m;
  }
  algorithm {
    operation sheetDimple;
  }
}
