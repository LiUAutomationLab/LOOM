MT Sphere {
  descriptor {
    version "0.12"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Native closed sphere at an MT-supplied center with an explicit physical radius. diameter above zero sizes it by its diameter instead of radius. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a single sphere at one specific center point with a fixed radius."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point center required;
    parameter Length radius domain [0.000001 m,1000 m] default 0.08 m;
    parameter Length diameter domain [0 m,20 m] default 0 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation sphere;
  }
}
