MT AirfoilSectionConstructor {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Two airfoil splines that run from the leading edge to the trailing edge in the supplied section plane.";
    concepts { Language.MethodInterface; Geometry.AirfoilSection; }
  }
  contract {
    interface Method section {
      input Length chord;
      input Length leadingEdgeX;
      input Length station;
      input Real upperStrength;
      input Real lowerStrength;
      output SplineCurve upper;
      output SplineCurve lower;
    }
  }
}
