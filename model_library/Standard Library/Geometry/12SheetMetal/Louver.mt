MT Louver {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal forming tool: a louver, an opening length long and width wide through the base flange at the point at, with a tab hinged along one long side and lifted by angle (5 to 60 deg) toward the side the base's normal points to. The tab is as wide as the opening, so it just covers it when flat. rotation turns the louver about the sheet normal. The flat pattern and DXF show the blank as cut: the tab lies in the opening with a slit of width slit (0 means a third of the thickness) round its three free sides, the hinge side uncut."; useWhen "Use it to create a hinged ventilation opening in a sheet flange, unlike a simple cut or a raised stiffening rib."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point at required;
    parameter Length length domain [0.001 m,1 m] default 0.02 m;
    parameter Length width domain [0.001 m,1 m] default 0.008 m;
    parameter Angle angle domain [5 deg,60 deg] default 30 deg;
    parameter Length slit domain [0 m,0.01 m] default 0 m;
    parameter Angle rotation domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation sheetLouver;
  }
}
