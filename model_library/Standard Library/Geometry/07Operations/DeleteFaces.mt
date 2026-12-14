MT DeleteFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native delete face (defeaturing): removes faces and lets the neighbouring faces close the gap, as when a rounded edge, a hole or a boss is taken off. Name the faces with selector (a comma-separated union of: all, planar, curved, cylindrical, top, bottom, vertical, horizontal, normal:+x, normal:-x, normal:+y, normal:-y, normal:+z, normal:-z), with at (points on the model; the face nearest each point within 2% of the solid's size), or both: the selector narrows first. To leave the gap open instead (an open skin, no healing), use Delete faces open."; useWhen "Use it to remove a face like a boss or hole, letting neighbouring faces close the gap."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String selector default "";
    parameter List<Point> at default [];
  }
  algorithm {
    operation deleteFaces;
  }
}
