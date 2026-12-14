MT BusinessFuselage extends AircraftConfiguratorV2.library.Fuselages.SectionedFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "Business-jet fuselage reusing the same smooth body and structural skeleton, with aft engine datums and a T-tail policy."; }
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
      engineMounts source algorithm.aftMounts;
      engineStyle source algorithm.aftStyle;
      tailStyle source algorithm.tTailStyle;
      wingRoots source algorithm.attachments.wingRoots;
      tailRoot source algorithm.attachments.tailRoot;
      tailEnabled source algorithm.shape.tailEnabled;
    }
  }
  algorithm {
    let List<PlanarFrame> aftMounts = [{origin: {coordinates: [0.77 * inputs.length, -0.44 * inputs.width, 0.12 * inputs.height]}, heading: 0 deg}, {origin: {coordinates: [0.77 * inputs.length, 0.44 * inputs.width, 0.12 * inputs.height]}, heading: 0 deg}];
    let String aftStyle = "aft";
    let String tTailStyle = "t-tail";
  }
}
