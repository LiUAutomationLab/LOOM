MT EdgeThroughPoints {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The exact edge that a few points say: 2 points give a straight edge, 3 an arc (start, middle, end), 4 a full circle (the first point again last). A linked edge of a neighbour comes into a part as such points, and this makes the edge a sketch can follow."; useWhen "Use it to turn the points of a linked edge into a curve that a sketch can link to."; }
  outputs {
    output Curve curve;
    output Length length;
  }
  parameters {
    parameter List<Point> points required;
  }
  steps {
    operation edgeThroughPoints;
  }
}
