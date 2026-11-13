MT ThinWingSegment extends WingTutorial.library.WingSegment {
  descriptor { usage Template; }
  naturalLanguage { summary "A chainable wing segment with the thin tutorial skin. It uses the same root and tip attachment convention as WingSegment."; }
  methodSignature {
    implements WingTutorial.library.WingSegmentConstructor {
      instanceName source configuration.instanceName;
      root source configuration.root;
      length source configuration.length;
      sweep source configuration.sweep;
      rootChord source configuration.rootChord;
      tipChord source configuration.tipChord;
      solid source algorithm.namedSolid;
      tip source algorithm.tipFrame;
    }
  }
  algorithm {
    redeclare skin = WingTutorial.ThinWingSkin;
  }
}
