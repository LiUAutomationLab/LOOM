MT GuidedLoft {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A loft through closed profiles in order whose skin follows guide curves (guides, the rails): each guide should touch, or pass close to, every profile, running from the first to the last. fit stretch (the default) pulls each part of the section toward the guide nearest it (one guide: the section is stretched toward it, its far side kept); fit scale grows or shrinks the whole section evenly about its middle so it reaches the guides. continuity C0, C1 or C2 is how smooth the skin is through the sections. Without guides it is a plain smooth loft. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view); pieces one makes a joined loft one body with what it only touches (separate keeps such pieces as bodies of their own)."; useWhen "Use it when the loft skin must follow specific guide curves that touch every profile, unlike a standard loft with straight sides."; concepts { Geometry.Solid; } }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<ClosedProfile> profiles required;
    parameter List<Curve> guides default [];
    parameter String fit domain ["stretch", "scale"] default "stretch";
    parameter String continuity domain ["C0", "C1", "C2"] default "C2";
    parameter String pieces domain ["separate", "one"] default "separate";
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation guidedLoft;
  }
}
