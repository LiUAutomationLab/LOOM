MT BezierSurface {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Construct a native bicubic Bezier face from a supplied four-by-four control net. The MT caller defines the complete surface shape."; }
  methodSignature {
    input List<List<Point>> controlPoints source configuration.controlPoints;
    output Surface surface;
  }
  configuration {
    parameter List<List<Point>> controlPoints required;
  }
  algorithm {
    operation bezierSurface;
    arguments { controlPoints = inputs.controlPoints; }
  }
}
