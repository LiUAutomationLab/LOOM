MT Hem {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal hem: the sheet edge nearest each point in at folded right back (180 deg) over the face it is picked on, leaving gap between the two layers, with a return of the given length. Hems stiffen an edge and take away its sharpness. Where an inset leaves the flange short of its edge, a relief (rectangular, round or none; width and depth default to the thickness and to bend radius + thickness) is notched into the sheet beside it so the bend does not tear. style open leaves gap between the layers, closed crushes them flat, teardrop folds on to 200 deg round a round opening of diameter gap (at least 1.5 times the thickness). startInset and endInset shorten the hem from the ends of the edge. A curved edge of the base (an arc, circle or spline) is hemmed too: the fold is swept along it, and picks whose edges join end to end make one hem. bendTable names a shop bend table (a CSV or Excel (.xlsx, .xls) file in Specs/bend_tables, the example Mild steel DIN 6935 example ships with MT Studio: allowance or deduction by thickness, radius and angle, interpolated) for this feature's bends only, in place of the part's bend method. kFactor, when given, is this hem's own K-factor. relief obround is the round-ended notch (the same as round); reliefRatio sizes the relief as ratio x thickness (0.05 to 2). flip folds the hem toward the other face (SolidWorks' reverse direction). position sets the hem against the edge as an Edge flange's does: bend outside (the fold starts at the edge), material inside (the hem's outside flush with the edge, the sheet cut back) or material outside. cornerGap, when given, mitres hems on edges picked together that meet at a corner, leaving that gap (SolidWorks' miter gap). style double (as Inventor's double hem) folds the edge back as an open hem and then folds the end of that return back again over its outer face, the same length and gap: three layers in a Z, two bends in the flat pattern and bend table."; useWhen "Use it to fold a sheet edge 180 degrees back over the face, leaving a gap, for a simple return."; }
  methodSignature {
    value Solid sheet source configuration.sheet;
    value List<Point> at source configuration.at;
    value Length length source configuration.length;
    value Length gap source configuration.gap optional;
    value Length startInset source configuration.startInset;
    value Length endInset source configuration.endInset;
    value String relief source configuration.relief;
    value Length reliefWidth source configuration.reliefWidth;
    value Length reliefDepth source configuration.reliefDepth;
    value String style source configuration.style;
    value Length radius source configuration.radius;
    value Angle rollAngle source configuration.rollAngle;
    value String bendTable source configuration.bendTable;
    value Real kFactor source configuration.kFactor optional;
    value Real reliefRatio source configuration.reliefRatio optional;
    value Boolean flip source configuration.flip;
    value String position source configuration.position;
    value Length cornerGap source configuration.cornerGap optional;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter Length length domain [0.0001 m,100 m] default 0.008 m;
    parameter Length gap domain [0.00001 m,0.1 m] optional;
    parameter Length startInset domain [0 m,100 m] default 0 m;
    parameter Length endInset domain [0 m,100 m] default 0 m;
    parameter String relief domain ["rectangular", "round", "obround", "none"] default "rectangular";
    parameter Length reliefWidth domain [0 m,0.1 m] default 0 m;
    parameter Length reliefDepth domain [0 m,0.5 m] default 0 m;
    parameter String style domain ["open", "closed", "teardrop", "rolled", "double"] default "open";
    parameter Length radius domain [0 m,0.1 m] default 0 m;
    parameter Angle rollAngle domain [90 deg,330 deg] default 270 deg;
    parameter String bendTable default "";
    parameter Real kFactor domain [0,1] optional;
    parameter Real reliefRatio domain [0.05,2] optional;
    parameter Boolean flip default false;
    parameter String position domain ["bend outside", "material inside", "material outside"] default "bend outside";
    parameter Length cornerGap domain [0 m,0.01 m] optional;
  }
  algorithm {
    operation sheetHem;
  }
}
