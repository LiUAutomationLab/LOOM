MT SketchPoints {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "plane passes the sketch plane on; points are the points drawn on their own in a sketch (point statements no line, arc or circle uses: hole centres), in 3D on the sketch plane, in the order they were drawn. Give plane the Sketch's plane output; points goes to Hole series (at) for a hole at every sketch point, or to any feature that takes points. A sketch of points alone is allowed. count is how many there are."; useWhen "Use it to list the standalone points drawn in a sketch, such as hole centres, without any connecting lines or arcs."; }
  methodSignature {
    values configuration;
    output Plane plane;
    output List<Point> points;
    output Integer count;
  }
  configuration {
    parameter Plane plane required;
  }
  algorithm {
    operation sketchPoints;
  }
}
