MT PlaneThroughEdges {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "The plane through two straight edges of a solid: at holds a point on each edge (pick them in the 3D view, away from the corners). The edges must lie in one plane (parallel, or meeting at a corner); skew edges are refused and the gap is reported. The origin is the middle of the first edge. lines, two lines (sketch lines, Line modules, edge axes), gives the plane through them instead; then solid and at are not needed."; useWhen "Use it to define a reference plane passing through two straight edges of a solid."; }
  outputs {
    value Solid solid source parameters.solid optional;
    value List<Point> at source parameters.at;
    value List<Line> lines source parameters.lines;
    output Plane plane;
  }
  parameters {
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter List<Line> lines default [];
  }
  steps {
    operation planeThroughEdges;
  }
}
