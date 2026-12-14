MT ChamferEdgesAngle {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native chamfer given by a distance along the first face at an edge and the angle the bevel makes with that face (45 deg is the symmetric chamfer). Edges chosen by selector (default all). Selector is a comma-separated union of: all, straight, circular, holes (the rims of bores, holes and slot ends), convex, concave (straight edges at an outside or an inside corner), parallel-x, parallel-y, parallel-z, top, bottom. The distance must be smaller than half of the shortest selected adjacent edge. Optional at: points on the model; only the edge nearest each point (within 2% of the solid's size) is treated, so an edge is named by a point whose coordinates can follow the parameters. Optional except: points on edges to leave out, so `all` with a few edges excepted treats every edge but those (keeping edges, as SolidWorks and CATIA call it). flip measures the distance and the angle from the other face of each edge."; useWhen "Use it to chamfer an edge with a specific distance and angle, for a symmetric 45-degree cut use ChamferEdges."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length distance domain [0.000001 m,100 m] default 0.005 m;
    parameter Angle angle domain [0.001 deg,89.9 deg] default 45 deg;
    parameter String selector default "all";
    parameter List<Point> at default [];
    parameter List<Point> except default [];
    parameter Boolean flip default false;
  }
  algorithm {
    operation chamferEdgesAngle;
  }
}
