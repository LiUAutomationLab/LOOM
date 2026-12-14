MT PcbFromGerber {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A circuit board for designing its enclosure: path is the board outline Gerber (the Edge.Cuts, GKO or GM1 layer, RS-274X, millimetres or inches) inside the model library; its largest loop is the outline and the others are cut-outs. drills (optional) is the Excellon drill file: every hole is drilled through. placement (optional) is a placement CSV with Ref, PosX, PosY and Side (and SizeX, SizeY, Height in mm when known; 3 x 3 x 2 mm otherwise): each part stands on its side of the board as a box, the room it needs. The board lies on the XY plane, thickness thick. copper and copperBottom (optional) are the copper layer Gerbers (F.Cu / GTL, B.Cu / GBL): their pads, tracks and pours stand copperThickness (35 um) proud of the board; silk and silkBottom (optional) are the silk-screen layers (GTO, GBO), silkThickness thick on top of everything. finish names the surface finish (HASL, ENIG, OSP ...), kept as a property."; useWhen "Use it to create a solid enclosure from Gerber files when you need to design a case around a circuit board."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter String drills default "";
    parameter String placement default "";
    parameter Length thickness domain [0.0001 m,0.01 m] default 1.6 mm;
    parameter String copper default "";
    parameter String copperBottom default "";
    parameter String mask default "";
    parameter String maskBottom default "";
    parameter Length maskThickness domain [0.000001 m,0.001 m] default 0.02 mm;
    parameter String silk default "";
    parameter String silkBottom default "";
    parameter Length copperThickness domain [0.000001 m,0.001 m] default 0.035 mm;
    parameter Length silkThickness domain [0.000001 m,0.001 m] default 0.02 mm;
    parameter String finish domain ["", "HASL", "lead-free HASL", "ENIG", "OSP", "immersion silver", "immersion tin", "hard gold"] default "";
  }
  algorithm {
    operation pcbFromGerber;
  }
}
