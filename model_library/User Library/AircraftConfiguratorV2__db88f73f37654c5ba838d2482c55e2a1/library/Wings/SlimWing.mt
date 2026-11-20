MT SlimWing extends AircraftConfiguratorV2.library.Wings.TangentWing {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the wing assembly with its common root section and a thinner tangent-spline tip. Root attachment geometry is preserved while outboard thickness changes."; }
  methodSignature {
    implements Geometry.Interfaces.WingConstructor {
      instanceName source configuration.instanceName;
      root source configuration.root;
      semiSpan source configuration.semiSpan;
      sweep source configuration.sweep;
      rootChord source configuration.rootChord;
      profile source configuration.profile;
      tipChord source configuration.tipChord;
      side source configuration.side;
      ribCount source configuration.ribCount;
      solid source algorithm.namedSolid;
      rootSections source algorithm.rootSections;
      tipSections source algorithm.tipSections;
      tip source algorithm.tipFrame;
      engineMount source algorithm.mountFrame;
      ribFrames source algorithm.stations.frames;
      ribChords source algorithm.ribChords;
    }
  }
  algorithm {
    redeclare tipProfile = Geometry.Profiles.ThinPlacedAirfoilSection;
  }
}
