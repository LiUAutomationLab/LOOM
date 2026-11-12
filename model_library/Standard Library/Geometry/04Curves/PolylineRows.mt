MT PolylineRows extends Geometry.Curves.InterpolateRows {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Inherit ordered row traversal and construct a piecewise straight polyline through each row.";
    concepts { Language.Inheritance; Language.ReplaceableComponent; Geometry.Curve; }
  }
  algorithm {
    redeclare curve = Geometry.Curves.Polyline;
  }
}
