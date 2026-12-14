MT UnstitchSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Takes a sewn surface apart into its faces, each its own surface, first is the first, surfaces all of them in order and count how many there are. With points at, only the faces nearest them come apart: surfaces lists those faces, then the rest sewn together as one surface, and count is how many surfaces that makes."; useWhen "Use it to split a sewn surface into individual faces, for example to process them separately."; }
  methodSignature {
    values configuration;
    output Surface first;
    output List<Surface> surfaces;
    output Integer count;
  }
  configuration {
    parameter Surface surface required;
    parameter List<Point> at default [];
  }
  algorithm {
    operation unstitchSurface;
  }
}
