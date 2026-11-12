MT PointConstructor {
  descriptor { role Interface; }
  naturalLanguage {
    summary "A point construction accepts three length coordinates and produces a Point. Absolute and origin-relative constructions share this typed interface.";
    concepts { Language.MethodInterface; Geometry.Point3D; }
  }
  contract {
    interface Method coordinatePoint {
      input Length x;
      input Length y;
      input Length z;
      output Point point;
    }
  }
}
