MT LoftSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native solid through circle profiles in the order supplied: straight (ruled) sides between neighbouring sections and a flat cap on the first and the last. Use it for bodies described by round sections, such as a fuselage, a bottle or a tapered tube. Needs 2 to 64 profiles; neighbouring sections must have different centres. For the open surface through the same sections use LoftSurface."; useWhen "Use it to create a solid from circular profiles with straight sides and flat caps, for outlines use LoftSketches."; }
  methodSignature {
    value List<Profile> profiles source configuration.profiles;
    output Solid solid;
  }
  configuration {
    parameter List<Profile> profiles required;
  }
  algorithm {
    operation loftSolid;
  }
}
