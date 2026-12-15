MT EdgeFlange {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Native sheet-metal edge flange: on the sheet edge nearest each point in at, a true cylindrical bend and a flat flange of the given length (measured from the end of the bend), turned by angle (90 deg is upright, up to 180). The flange bends toward the face the edge is picked on: a point on the top face's edge bends up, on the bottom face's edge down. The bend radius is the sheet's unless bendRadius is set. Where an inset leaves the flange short of its edge, a relief (rectangular, round or none; width and depth default to the thickness and to bend radius + thickness) is notched into the sheet beside it so the bend does not tear. startInset and endInset shorten the flange from the ends of the edge (to clear a corner or make a tab). With corner closed, flanges on two edges picked together that meet at a corner each run into the corner and are mitred on the plane between them, leaving cornerGap. Works on the base or on an earlier flange, so flanges chain. lengthFrom says where length is measured from: the bend end (the flat flange alone), the outer or inner virtual sharp, or the outer tangent of the bend. position sets the flange against the edge: bend outside (the bend starts at the edge), material inside (the flange's outside flush with the edge) or material outside (its inside flush); the sheet is cut back to make room. relief tear slits the sheet beside an inset flange instead of notching it. flip bends the flange toward the other face. The edge may be curved (an arc, a circle, a spline in the face of the base): the same bend and flange are then swept along it with the face normal held fixed, and picks whose edges join end to end (a curved edge running on into straight ones) make one flange, mitred where they meet; length, angle, bendRadius, lengthFrom, position, setBack, insets and reliefs work the same, corner does not apply. Its flat pattern is the blank of a stretch or shrink flange: the edge moved out by the developed length. startTaper and endTaper lean the two sides of the flange in by that angle from where its flat part starts, for a tapered (trapezoid) flange; straight edges only. outline is a sketched outline of the flange's flat part, as SolidWorks' Edit flange profile: points (x along the edge from its start, y up the flange from the end of the bend) round a closed polygon with one side on y = 0, where the flange meets its bend; it sets the flange's width, its insets and its length, and the flat pattern takes the same outline. bendTable names a shop bend table (a CSV or Excel (.xlsx, .xls) file in Specs/bend_tables, the example Mild steel DIN 6935 example ships with LOOM: allowance or deduction by thickness, radius and angle, interpolated) for this feature's bends only, in place of the part's bend method. kFactor, when given, is this feature's own K-factor: its bends take angle x (radius + kFactor x thickness) whatever the part's bend method. relief obround is the round-ended notch (the same as round). reliefRatio, when given, sizes the relief from the thickness as SolidWorks does: ratio x thickness wide, running ratio x thickness past the bend (0.05 to 2; a reliefWidth or reliefDepth typed in still wins). lengths gives each picked edge its own length, in the order of at; upTo runs every flange up to a point (a vertex): its flat part ends where the point lies along the flange, straight edges only. (To offset the bend from the edge, use setBack.)"; useWhen "Use it to add a flat flange of a specific length and angle to a sheet edge, straight or curved. setBack moves the bend that far inside the picked edge (on top of position), the sheet cut back to it: for a flange whose edge was drawn short of where the bend begins."; }
  outputs {
    value Solid sheet source parameters.sheet;
    value List<Point> at source parameters.at;
    value Length length source parameters.length;
    value Angle angle source parameters.angle;
    value Length bendRadius source parameters.bendRadius;
    value Length startInset source parameters.startInset;
    value Length endInset source parameters.endInset;
    value String relief source parameters.relief;
    value Length reliefWidth source parameters.reliefWidth;
    value Length reliefDepth source parameters.reliefDepth;
    value String corner source parameters.corner;
    value Length cornerGap source parameters.cornerGap optional;
    value String lengthFrom source parameters.lengthFrom;
    value String position source parameters.position;
    value Boolean flip source parameters.flip;
    value Length setBack source parameters.setBack;
    value Angle startTaper source parameters.startTaper;
    value Angle endTaper source parameters.endTaper;
    value List<Point> outline source parameters.outline optional;
    value String bendTable source parameters.bendTable;
    value Real kFactor source parameters.kFactor optional;
    value Real reliefRatio source parameters.reliefRatio optional;
    value List<Length> lengths source parameters.lengths optional;
    value Point upTo source parameters.upTo optional;
    value Point upToFace source parameters.upToFace optional;
    value Solid upToSolid source parameters.upToSolid optional;
    value Boolean merge source parameters.merge;
    output Solid solid;
  }
  parameters {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter Length length domain [0.0001 m,100 m] default 0.02 m;
    parameter Angle angle domain [1 deg,180 deg] default 90 deg;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter Length startInset domain [0 m,100 m] default 0 m;
    parameter Length endInset domain [0 m,100 m] default 0 m;
    parameter String relief domain ["rectangular", "round", "obround", "tear", "none"] default "rectangular";
    parameter Length reliefWidth domain [0 m,0.1 m] default 0 m;
    parameter Length reliefDepth domain [0 m,0.5 m] default 0 m;
    parameter String corner domain ["open", "closed", "welded"] default "open";
    parameter Length cornerGap domain [0 m,0.01 m] optional;
    parameter String lengthFrom domain ["bend end", "outer", "inner", "tangent"] default "bend end";
    parameter String position domain ["bend outside", "material inside", "material outside"] default "bend outside";
    parameter Boolean flip default false;
    parameter Length setBack domain [0 m,0.5 m] default 0 m;
    parameter Angle startTaper domain [0 deg,79 deg] default 0 deg;
    parameter Angle endTaper domain [0 deg,79 deg] default 0 deg;
    parameter List<Point> outline optional;
    parameter String bendTable default "";
    parameter Real kFactor domain [0,1] optional;
    parameter Real reliefRatio domain [0.05,2] optional;
    parameter List<Length> lengths optional;
    parameter Point upTo optional;
    parameter Point upToFace optional;
    parameter Solid upToSolid optional;
    parameter Boolean merge default false;
  }
  steps {
    operation edgeFlange;
  }
}
