MT TubeCentreLine {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The centre line of a tube, bar or duct found from the solid itself (Open CASCADE middle path between its two flat end faces), for a tube that came in as plain geometry such as a STEP file. curve is the centre line, length its developed length; corners are the end points and the corners between straights, ready to feed Bent tube (points), with bendRadius, diameter and wall, so the tube can be rebuilt as an editable Bent tube and its bend table exported. bends counts the bends. A solid with spline pieces in its centre line is refused (a bender makes straights and circular bends)."; useWhen "Extract the centre line, length, and bend data from a plain solid tube, such as one imported from a STEP file."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output List<Point> corners;
    output Length bendRadius;
    output Integer bends;
    output Length diameter;
    output Length wall;
  }
  configuration {
    parameter Solid solid required;
  }
  algorithm {
    operation tubeCentreLine;
  }
}
