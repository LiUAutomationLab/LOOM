MT BoundaryFill {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Boundary fill: the solids, planes and surfaces given (a filled surface, a patch, a planar face) cut space into cells (Open CASCADE BOPAlgo_MakerVolume) and the cells holding the points in at are kept and joined into one solid (several if they do not touch). The planes are cut to twice the box round the solids, so a plane through a part splits it; a surface cuts only as far as it reaches. Fill the space between parts, take the region several bodies share, or keep one slice of a part. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. keepTools true keeps the tool bodies in the result beside the filled cells (one multi-body part); false (the default) gives the cells alone, the tools removed."; useWhen "Use it to keep the specific volume cell defined by your solids, planes, and surfaces that contains your test points."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter List<Plane> planes default [];
    parameter List<Surface> surfaces default [];
    parameter List<Point> at required;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Boolean keepTools default false;
  }
  algorithm {
    operation boundaryFill;
  }
}
