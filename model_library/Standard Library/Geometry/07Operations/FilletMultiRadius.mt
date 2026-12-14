MT FilletMultiRadius {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Multiple radius fillet: each edge named by a point on it (at) gets its own radius from radii, the first radius for the first point and so on, all in one fillet so the blends meet properly where edges share a corner. A single radius in radii is used for every point. Edges tangent to a named edge are rounded with it, at its radius. Each point must name one edge (a point at a corner names several: move it to the middle of the edge), and an edge may be named once. The radius must be smaller than half of the shortest adjacent edge."; useWhen "Use it when each edge in a connected group needs a different constant radius, ensuring the blends meet properly."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter List<Length> radii domain [0.000001 m,100 m] default [5 mm];
  }
  algorithm {
    operation filletMultiRadius;
  }
}
