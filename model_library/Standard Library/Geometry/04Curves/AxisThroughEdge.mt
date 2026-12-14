MT AxisThroughEdge {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The axis an edge of a solid gives: a straight edge is the axis itself, end to end; a circular edge (a hole rim, a rounded end) gives the circle axis through its centre, as long as the circle is wide. at is a point on the edge (pick it in the 3D view)."; useWhen "Use it to get the axis of a straight or circular edge, for a round face use AxisThroughRound."; }
  methodSignature {
    values configuration;
    output Line axis;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  algorithm {
    operation axisThroughEdge;
  }
}
