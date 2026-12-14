MT PointFromEdges {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A point on a flat face placed by distances from two of its edges, as a hole or a boss is dimensioned from two sides of a plate: at picks the face, edgeAt picks two straight edges (that cross: two sides of the face) and distances gives how far in from each, measured square to the edge within the face. The point carries the face normal as its direction and follows the part when it changes."; useWhen "Place a point on a flat face using distances from two crossing straight edges, like dimensioning a hole from a plate's sides."; }
  methodSignature {
    values configuration;
    output Point point;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter List<Point> edgeAt required;
    parameter List<Length> distances default [10 mm, 10 mm];
  }
  algorithm {
    operation pointFromEdges;
  }
}
