MT AutoPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A point worked out from whatever you pick on the solid, 1 to 3 picks (at): a corner gives itself; a circular edge, a sphere or a torus its centre; any other edge or face the point of it under the pick; two edges where they cross (or halfway across the gap); an edge and a face where the edge pierces the face; two corners the point halfway between; three flat faces the point they share. method says which construction was used."; useWhen "Pick it to get a point from a corner, circular edge, or face, automatically choosing the right type based on your pick."; }
  methodSignature {
    values configuration;
    output Point point;
    output String method;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  algorithm {
    operation autoPoint;
  }
}
