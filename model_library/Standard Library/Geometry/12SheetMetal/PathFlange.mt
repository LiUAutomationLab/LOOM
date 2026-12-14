MT PathFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal path flange: a sheet made along a path. points are the corners of the sheet's centre line (3 or more, in one plane); the strip is width wide, thickness thick, runs mid-thickness on that line and has a bend of bendRadius (inside) at every corner. The strip extends from the plane of the points along the normal the first turn makes (the right-hand side of the first corner). Segment lengths are measured along the centre line between corners, so a segment must be longer than the setbacks of its bends. The result is a sheet with its rules (thickness, bend radius, K-factor): add flanges, vents and tabs to it, and Flat pattern, Export DXF and Bend table list its bends. rule picks a named sheet rule, which sets the thickness, bend radius, K-factor and material. From an existing sheet: give sheet and at (a point on one of its edges) and the path runs off that edge instead, as chained flanges the whole edge long with the sheet's thickness and K-factor: points (2 or more, in the plane square to the edge) are the corners of the centre line, the first the virtual sharp of the bend at the edge (the bend starts at the edge, so that sharp lies its set-back past it: only the shape of the path counts, not where its first point is); every corner, the edge included, is a bend of bendRadius. width, thickness, kFactor and rule are then the sheet's own. path, in place of points, is an open sketch (or polyline) of straight lines: its corners are the points, as SolidWorks' base flange from an open sketch."; useWhen "Use it to create a sheet-metal part that follows a curved path defined by points, rather than a flat base flange."; }
  methodSignature {
    value List<Point> points source configuration.points;
    value Length width source configuration.width;
    value Length thickness source configuration.thickness;
    value Length bendRadius source configuration.bendRadius;
    value Real kFactor source configuration.kFactor;
    value String rule source configuration.rule;
    value Solid sheet source configuration.sheet optional;
    value List<Point> at source configuration.at;
    value Curve path source configuration.path optional;
    output Solid solid;
  }
  configuration {
    parameter List<Point> points default [];
    parameter Length width domain [0.001 m,100 m] default 0.04 m;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Length bendRadius domain [0.00005 m,0.5 m] default 0.002 m;
    parameter Real kFactor domain [0,1] default 0.44;
    parameter String rule domain specNames("sheet_rules", "optional") default "";
    parameter Solid sheet optional;
    parameter List<Point> at default [];
    parameter Curve path optional;
  }
  algorithm {
    operation sheetPath;
  }
}
