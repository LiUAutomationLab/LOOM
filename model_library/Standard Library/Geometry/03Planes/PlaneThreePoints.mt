MT PlaneThreePoints {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The plane through three points (Open CASCADE GC_MakePlane). The origin is the first point; the normal follows the right-hand rule from first to second to third, so listing them anticlockwise seen from above gives a normal pointing up. Three points on one line are refused."; useWhen "Use it to define a plane by picking three specific points, such as the origin and two axis points."; }
  methodSignature {
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Point first required;
    parameter Point second required;
    parameter Point third required;
  }
  algorithm {
    operation planeThroughThreePoints;
  }
}
