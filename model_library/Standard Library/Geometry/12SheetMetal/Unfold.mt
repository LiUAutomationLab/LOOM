MT Unfold {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Unfold in place: the sheet laid flat, as Flat pattern makes it, remembering the folded part. Cut it like any sheet: holes, slots and cuts that run across the bend zones; then Refold it, and every cut is carried back onto the folded part (around the bends too). The flat pattern of the refolded part shows the cuts exactly as they were made on the flat. bends: points on the bends to unfold (pick them in the 3D view); the others stay bent and move with their panel, so a part can be opened up one bend at a time (unset: every bend). fixed: a point on the panel that stays where it is (unset: the base); the rest is laid flat around it. Refold remembers both."; useWhen "Use it to flatten a sheet in place, keeping the folded part linked, unlike FlatPattern which creates a separate flat solid."; }
  methodSignature {
    value Solid sheet source configuration.sheet;
    value List<Point> bends source configuration.bends;
    value List<Point> fixed source configuration.fixed;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> bends default [];
    parameter List<Point> fixed default [];
  }
  algorithm {
    operation sheetUnfoldInPlace;
  }
}
