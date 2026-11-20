MT ThinWingSkin extends WingTutorial.WingSkin {
  descriptor { usage Template; }
  naturalLanguage {
    summary "The WingSkin algorithm with a thinner compatible airfoil at both the root and tip. Its ports, planform and skin construction are inherited.";
    concepts { Language.Inheritance; Language.ReplaceableComponent; Geometry.AirfoilSection; }
  }
  methodSignature {
    implements WingTutorial.library.WingSkinConstructor {
      span source configuration.span;
      sweep source configuration.sweep;
      rootChord source configuration.rootChord;
      tipChord source configuration.tipChord;
      upperStrength source configuration.upperStrength;
      lowerStrength source configuration.lowerStrength;
      upperSkin source algorithm.upperSkin.surface;
      lowerSkin source algorithm.lowerSkin.surface;
      rootCap source algorithm.rootCap.surface;
      tipCap source algorithm.tipCap.surface;
    }
  }
  algorithm {
    redeclare root = WingTutorial.ThinAirfoilSection;
    redeclare tip = WingTutorial.ThinAirfoilSection;
  }
}
