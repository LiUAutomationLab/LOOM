MT LoftSketches {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  about { summary "Native solid through outlines drawn in sketches, in the order supplied: straight (ruled) sides between neighbouring sections and a flat cap on the first and the last. Use it for bodies whose sections are not round, such as an oval or double-bubble fuselage, a hull or a duct. Needs 2 to 64 sketch profiles on different planes, each one closed outline. Outlines with the same lines and arcs in the same order (a rounded rectangle to a larger one) keep their edges: one true face each, exact at any size, and points changes nothing. Other outlines (a rectangle to a circle, a spline) are resampled to the same number of points and joined by flat strips, so sharp corners come out slightly rounded; points sets how many, 64 by default, and every later cut takes longer with more, so give both outlines the same edges rather than raising it. Draw the sections the same way round or not, they are lined up. For round sections use LoftSolid. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a solid from closed sketch profiles with straight sides and flat caps, for circle profiles use LoftSolid."; }
  outputs {
    value List<ClosedProfile> profiles source parameters.profiles;
    output Solid solid;
  }
  parameters {
    parameter List<ClosedProfile> profiles required;
    parameter List<Point> contours default [];
    parameter Integer points domain [16,2048] default 64;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  steps {
    operation loftSketches;
  }
}
