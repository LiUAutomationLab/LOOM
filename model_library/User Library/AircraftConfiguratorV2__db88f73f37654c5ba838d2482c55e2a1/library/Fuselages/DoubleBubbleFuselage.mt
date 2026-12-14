MT DoubleBubbleFuselage extends AircraftConfiguratorV2.library.Fuselages.SectionedFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "Twin-lobed fuselage with a real waisted spline section. The same longitudinal laws and attachments are reused."; }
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
  algorithm {
    redeclare shape = AircraftConfiguratorV2.library.Fuselages.DoubleBubbleStations;
    redeclare body = Geometry.Solids.DoubleBubbleStationBody;
  }
}
