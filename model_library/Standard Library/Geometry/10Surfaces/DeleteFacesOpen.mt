MT DeleteFacesOpen {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Delete face with heal off: the faces named by selector or at (points on them, picked in the 3D view) are taken off the solid and nothing closes the gap, so what is left is an open skin, a surface body: patch it with a surface of your own, thicken it, or stitch it back. Delete faces heals the gap instead."; useWhen "Use it to remove specific faces from a solid, leaving an open skin rather than a closed volume."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Solid solid required;
    parameter String selector default "";
    parameter List<Point> at default [];
  }
  algorithm {
    operation openFaces;
  }
}
