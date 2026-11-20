MT OffsetCircularSection extends Geometry.Profiles.CircularSection {
  descriptor { usage Template; }
  naturalLanguage {
    summary "A circular section that inherits the Standard Library construction and uses PointFromOrigin for the center point.";
    concepts { Language.Inheritance; Language.ReplaceableComponent; Geometry.Point3D; }
  }
  algorithm {
    redeclare center = Geometry.Points.PointFromOrigin;
  }
}
