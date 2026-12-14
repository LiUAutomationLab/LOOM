MT Unstitch {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Takes a solid apart into its faces: each face becomes its own surface (to trim, offset or thicken one of them), first is the first face (the bottom of a box), surfaces all of them in order and count how many there are. With points at, only the faces nearest them come apart: surfaces lists those faces, then the rest sewn together as one surface, and count is how many surfaces that makes."; useWhen "Use it to separate a solid into individual faces for trimming or offsetting; for a sewn surface use UnstitchSurface."; }
  methodSignature {
    values configuration;
    output Surface first;
    output List<Surface> surfaces;
    output Integer count;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at default [];
  }
  algorithm {
    operation unstitchSolid;
  }
}
