MT PointAtVertex {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The corner (vertex) of a solid nearest to a picked point, as a point that follows the part when it changes: picking snaps to edges and faces, this names the corner itself."; useWhen "Use it to name the specific corner of a solid nearest to a pick, for a point on a face use PointOnFace."; }
  methodSignature {
    values configuration;
    output Point point;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  algorithm {
    operation pointAtVertex;
  }
}
