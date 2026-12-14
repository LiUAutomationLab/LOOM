MT DivideFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Splits faces for programs that cannot take them whole (older CAD systems, some FEA meshers): closed splits every closed face (a full cylinder, a sphere) along its seam into splits + 1 pieces, continuity splits spline faces where they kink, both does both. The solid does not change shape."; useWhen "Use it to split closed faces like cylinders or spheres into pieces for CAD systems or FEA meshers that cannot take them whole."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String mode domain ["closed", "continuity", "both"] default "closed";
    parameter Integer splits domain [1,8] default 1;
  }
  algorithm {
    operation divideFaces;
  }
}
