MT Jog {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal jog: on the sheet edge nearest each point in at the sheet steps out of its plane and runs on flat again, two chained bends that turn opposite ways. height is the length of the flat between the two bends (the step is about height + 2 x (bend radius + thickness)), length the flat that follows. The first bend turns toward the face the edge is picked on, as an Edge flange does; bendRadius is the sheet's unless set; startInset and endInset shorten the jog from the ends of the edge. The flat pattern and bend table list both bends. bendTable names a shop bend table (a CSV or Excel (.xlsx, .xls) file in Specs/bend_tables, the example Mild steel DIN 6935 example ships with MT Studio: allowance or deduction by thickness, radius and angle, interpolated) for this feature's bends only, in place of the part's bend method. kFactor, when given, is this feature's own K-factor for its bends, in place of the part's bend method. angle is how far each of the two bends turns (90 deg, the default, steps square; less makes a sloping step). position sets the first bend against the edge as an Edge flange's does (bend outside, material inside, material outside). At a sketch line instead of an edge (as SolidWorks' Jog): leave at empty and give path, a line square across a rectangular base sheet, and hold, a point on the side that stays; the other side steps up (direction up, toward the base normal) or down, the first bend starting at the line, height the flat between the bends, and the flat after them is what is left of that side, so the blank stays the sheet you started with. Make it before flanges, hems or forms."; useWhen "Use it to create a step in the sheet thickness by adding two opposite bends at a specific point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at default [];
    parameter Length height domain [0.0001 m,100 m] default 0.01 m;
    parameter Length length domain [0.0001 m,100 m] default 0.02 m;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter Length startInset domain [0 m,100 m] default 0 m;
    parameter Length endInset domain [0 m,100 m] default 0 m;
    parameter String bendTable default "";
    parameter Real kFactor domain [0,1] optional;
    parameter Angle angle domain [1 deg,90 deg] default 90 deg;
    parameter String position domain ["bend outside", "material inside", "material outside"] default "bend outside";
    parameter Line path optional;
    parameter Point hold optional;
    parameter String direction domain ["up", "down"] default "up";
  }
  algorithm {
    operation sheetJog;
  }
}
