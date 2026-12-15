MT PointAtCentre {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The centre of the round thing nearest to a pick: a circular edge (a hole rim, a bolt circle, a rounded end) or a sphere or torus face. The point carries the circle axis as its direction (so it can place a hole or a fastener); radius is the circle radius (the sphere radius, the torus centre radius)."; useWhen "Pick it to find the exact center of a circular edge or spherical face, unlike AutoPoint which works on any pick."; }
  outputs {
    output Point point;
    output Length radius;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  steps {
    operation pointAtCentre;
  }
}
