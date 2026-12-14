MT Bead {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal forming tool: a half-round stiffening bead pressed along the line path in the base flange (the line is projected onto the base), toward the side the base's normal points to. radius is the radius of the round section, height how far the ridge stands above the sheet's surface (at most the radius). The bead keeps the sheet's own wall. The flat pattern and DXF show the blank flat."; useWhen "Use it to add a half-round stiffening bead along a line; for a raised strip with sloped sides use StiffeningRib."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Line path required;
    parameter Length height domain [0.0001 m,1 m] default 0.003 m;
    parameter Length radius domain [0.0005 m,1 m] default 0.004 m;
  }
  algorithm {
    operation sheetBead;
  }
}
