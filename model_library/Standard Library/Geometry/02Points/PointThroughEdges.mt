MT PointThroughEdges {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Where two edges of a solid cross (Open CASCADE BRepExtrema_DistShapeShape): at holds a point on each edge. Edges that pass each other give the point halfway across the gap between them; distance is that gap (0 when they cross)."; useWhen "Find the closest point where two edges of the same solid cross, given a point on each edge."; }
  outputs {
    output Point point;
    output Length distance;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  steps {
    operation pointThroughEdges;
  }
}
