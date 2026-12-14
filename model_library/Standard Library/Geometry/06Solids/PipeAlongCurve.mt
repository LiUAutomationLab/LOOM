MT PipeAlongCurve {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native circular sweep along an open polyline curve with rounded outside corners and flat end caps. Use it for bent tubes: handlebars, cables, hoses, exhaust and frame tubes. The radius must be smaller than the shortest bend radius. diameter above zero sizes the pipe by its diameter instead of radius; wall above zero makes it a hollow tube with that wall. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a circular pipe along a polyline path with rounded corners and flat caps."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve path required;
    parameter Length radius domain [0.000001 m,100 m] default 0.01 m;
    parameter Length diameter domain [0 m,200 m] default 0 m;
    parameter Length wall domain [0 m,100 m] default 0 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation pipeAlongCurve;
  }
}
