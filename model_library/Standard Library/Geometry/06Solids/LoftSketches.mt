MT LoftSketches {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native solid through outlines drawn in sketches, in the order supplied: straight (ruled) sides between neighbouring sections and a flat cap on the first and the last. Use it for bodies whose sections are not round, such as an oval or double-bubble fuselage, a hull or a duct. Needs 2 to 64 sketch profiles on different planes, each one closed outline. Every outline is resampled to the same number of points, so sharp corners come out slightly rounded (points sets how many: 64 by default, more for large or thin outlines); draw the sections the same way round or not, they are lined up. For round sections use LoftSolid. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a solid from closed sketch profiles with straight sides and flat caps, for circle profiles use LoftSolid."; }
  methodSignature {
    value List<ClosedProfile> profiles source configuration.profiles;
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<ClosedProfile> profiles required;
    parameter Integer points domain [16,2048] default 64;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation loftSketches;
  }
}
