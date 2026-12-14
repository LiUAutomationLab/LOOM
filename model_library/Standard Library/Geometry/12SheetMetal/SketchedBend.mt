MT SketchedBend {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal sketched bend: folds a plain base flange along the line path (projected onto the base). The side that contains the point hold stays flat; the other side bends up (toward the base's normal) or down by angle, the bend of bendRadius (the sheet's unless set) starting at the line. The line must run square across a rectangular sheet so the bent side is a rectangle. The flat length is kept: the flange is as long as the bent side less the bend's allowance, so the flat pattern is the sheet you started with. Make it before flanges, hems or forms; use Edge flange for anything else. linePosition says where the line lies on the flat sheet: at the start of the bend (on the side that stays flat), its centreline, its far end, or the outer mould line (where the outsides of the two sides would meet)."; useWhen "Use it to fold a flat sheet along a line path; for a cone use ConicalBend, for a slit use Rip."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Line path required;
    parameter Point hold required;
    parameter Angle angle domain [1 deg,180 deg] default 90 deg;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter String direction domain ["up", "down"] default "up";
    parameter String linePosition domain ["start", "centreline", "end", "mould line"] default "start";
  }
  algorithm {
    operation sheetFold;
  }
}
