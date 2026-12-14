MT ChamferEdges {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native symmetric chamfer on the edges chosen by selector (default all). Selector is a comma-separated union of: all, straight, circular, holes (the rims of bores, holes and slot ends), convex, concave (straight edges at an outside or an inside corner), parallel-x, parallel-y, parallel-z, top, bottom. The distance must be smaller than half of the shortest selected adjacent edge. Optional at: points on the model; only the edge nearest each point (within 2% of the solid's size) is treated, so an edge is named by a point whose coordinates can follow the parameters. Optional except: points on edges to leave out, so `all` with a few edges excepted treats every edge but those (keeping edges, as SolidWorks and CATIA call it). measure offset face moves the two faces in by distance and bevels where they meet (Offset face chamfer), so at faces less or more than 90 degrees apart the bevel stands distance off each face; edge (the default) measures along the faces. keepFeatures (bosses or features of the part, as bodies) keeps them whole: the part is chamfered without them and they are put back."; useWhen "Use it to cut a 45-degree bevel on edges with one constant distance on both faces."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length distance domain [0.000001 m,100 m] default 0.005 m;
    parameter String selector default "all";
    parameter List<Point> at default [];
    parameter List<Point> except default [];
    parameter String measure domain ["edge", "offset face"] default "edge";
    parameter List<Solid> keepFeatures default [];
  }
  algorithm {
    operation chamferEdges;
  }
}
