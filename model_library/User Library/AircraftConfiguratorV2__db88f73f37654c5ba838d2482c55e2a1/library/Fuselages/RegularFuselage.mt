MT RegularFuselage extends AircraftConfiguratorV2.library.Fuselages.SectionedFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "Conventional capped tangent-oval fuselage; the shared MT station and attachment laws supply all dimensions."; }
  methodSignature {
    implements Geometry.Interfaces.FuselageConstructor {
      length source configuration.length;
      width source configuration.width;
      height source configuration.height;
      rootChord source configuration.rootChord;
      profile source configuration.profile;
      solid source algorithm.body.solid;
      innerSolid source algorithm.core.solid;
      stringerPaths source algorithm.body.rails;
      memberReferences source algorithm.memberReferences;
      frameRange source algorithm.frameRange;
      longeronIndices source algorithm.longeronIndices;
      engineMounts source algorithm.engineMounts;
      engineStyle source algorithm.engineStyle;
      tailStyle source algorithm.tailStyle;
      wingRoots source algorithm.attachments.wingRoots;
      tailRoot source algorithm.attachments.tailRoot;
      tailEnabled source algorithm.shape.tailEnabled;
    }
  }
}
