MT FilletEdgesVariable {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native fillet whose radius changes steadily from radius at the start of each edge to endRadius at its end (a tapering round). Edges chosen by selector (default all). Selector is a comma-separated union of: all, straight, circular, holes (the rims of bores, holes and slot ends), convex, concave (straight edges at an outside or an inside corner), parallel-x, parallel-y, parallel-z, top, bottom; for example top rounds only the top rim. The radius must be smaller than half of the shortest selected adjacent edge. Plain cylinders have seam edges that cannot be filleted. Optional at: points on the model; only the edge nearest each point (within 2% of the solid's size) is treated, so an edge is named by a point whose coordinates can follow the parameters. Optional except: points on edges to leave out, so `all` with a few edges excepted treats every edge but those (keeping edges, as SolidWorks and CATIA call it)."; useWhen "Use it to round edges where the radius tapers steadily from a start value to a different end value."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length radius domain [0.000001 m,100 m] default 0.005 m;
    parameter Length endRadius domain [0.000001 m,100 m] default 0.01 m;
    parameter String selector default "all";
    parameter List<Point> at default [];
    parameter List<Point> except default [];
  }
  algorithm {
    operation filletEdgesVariable;
  }
}
