MT ThinWingSkin extends WingTutorial.WingSkin {
  descriptor { usage Template; }
  naturalLanguage {
    summary "The WingSkin algorithm with a thinner compatible airfoil at both the root and tip. Its ports, planform and skin construction are inherited.";
    concepts { Language.Inheritance; Language.ReplaceableComponent; Geometry.AirfoilSection; }
  }
  algorithm {
    redeclare root = WingTutorial.ThinAirfoilSection;
    redeclare tip = WingTutorial.ThinAirfoilSection;
  }
}
