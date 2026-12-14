MT Tab {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal tab: a rectangular tab standing out of the sheet edge nearest the point at, width wide and length long, centred where the point falls along the edge (kept on the edge). It lies in the sheet's own plane and is joined to the sheet, so it is part of the flat pattern and the DXF. Pair it with a Slot in the mating sheet for a self-locating joint."; useWhen "Add a rectangular tab standing out of the sheet edge at a specific point, for a flange along the whole edge use EdgeFlange."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length width domain [0.0001 m,10 m] default 0.01 m;
    parameter Length length domain [0.0001 m,10 m] default 0.006 m;
  }
  algorithm {
    operation sheetTab;
  }
}
