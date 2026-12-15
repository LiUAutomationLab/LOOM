MT FlatPattern {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Native sheet-metal flat pattern: the folded part laid flat in the plane of its base flange, as it is cut from the sheet before bending. The base keeps its holes and cuts; each flange and hem lies flat beside its edge, its bend taking the bend allowance angle x (bend radius + K-factor x thickness). Holes and cuts made after bending are carried: those in a flange lie flat with it, and a round hole or a cut that crosses a bend is unrolled into the bend zone. The part must be one sheet: two sheets joined in one part are refused, as each is cut on its own. Corner trims (CornerTrim) are cut from the flat pattern only. Swept flanges, rolled walls, cones and lofts with flat sides unfold too. fixed (optional): a point on the panel that stays put (pick it in the 3D view); the flat is laid in that panel's plane, the panel where it lies on the folded part (empty: the base). grain (optional): a click on a straight edge of the part; the flat is turned in its plane so that edge runs along the flat's X (the DXF x axis) and the cut list gives the blank along and across the grain, as SolidWorks' grain direction."; useWhen "Use it to get the flat cut shape of a folded sheet-metal part, for example to send it to a laser cutter."; }
  outputs {
    value Solid sheet source parameters.sheet;
    value List<Point> fixed source parameters.fixed;
    value List<Point> grain source parameters.grain;
    output Solid solid;
  }
  parameters {
    parameter Solid sheet required;
    parameter List<Point> fixed default [];
    parameter List<Point> grain default [];
  }
  steps {
    operation sheetUnfold;
  }
}
