MT RibVariants {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Compare a solid WingRib and a derived LightenedRib at different stations of the same default wing planform.";
    concepts { Language.Inheritance; Engineering.WingRib; Geometry.Solid; }
  }
  methodSignature {
    output Solid plainRib source algorithm.plain.solid;
    output Solid lightenedRib source algorithm.lightened.solid;
  }
  algorithm {
    module WingTutorial.WingRib plain;
    plain.station = -1.5 m;
    module WingTutorial.LightenedRib lightened;
    lightened.station = -3.5 m;
  }
}
