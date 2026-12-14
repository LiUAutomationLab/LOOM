MT ChamferEdgesTwoDistances {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native chamfer with a different distance on each of the two faces at an edge: distance is measured along the first face found at the edge, distance2 along the other (swap the two numbers if the bevel leans the wrong way). Edges chosen by selector (default all). Selector is a comma-separated union of: all, straight, circular, holes (the rims of bores, holes and slot ends), convex, concave (straight edges at an outside or an inside corner), parallel-x, parallel-y, parallel-z, top, bottom. The distance must be smaller than half of the shortest selected adjacent edge. Optional at: points on the model; only the edge nearest each point (within 2% of the solid's size) is treated, so an edge is named by a point whose coordinates can follow the parameters. Optional except: points on edges to leave out, so `all` with a few edges excepted treats every edge but those (keeping edges, as SolidWorks and CATIA call it). flip measures the first distance from the other face of each edge (the same as swapping the two distances)."; useWhen "Use it to bevel an edge with different distances on each face; for equal distances use ChamferEdges, for a distance and angle use ChamferEdgesAngle."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length distance domain [0.000001 m,100 m] default 0.005 m;
    parameter Length distance2 domain [0.000001 m,100 m] default 0.01 m;
    parameter String selector default "all";
    parameter List<Point> at default [];
    parameter List<Point> except default [];
    parameter Boolean flip default false;
  }
  algorithm {
    operation chamferEdgesTwoDistances;
  }
}
