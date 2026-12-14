MT RestrictGeometry {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Limits the kinds of geometry a solid uses, for an exchange partner that cannot read them all: bspline turns planes, extrusions, revolutions and offsets into B-splines; degree re-approximates B-splines to at most maxDegree and maxSegments spans; revolution turns cylinders, cones, spheres and tori into surfaces of revolution; elementary turns swept surfaces that are really planes or cylinders back into those."; useWhen "Use it to convert a solid's geometry types, like turning planes into B-splines, for an exchange partner that cannot read them all."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter String mode domain ["bspline", "degree", "revolution", "elementary"] default "bspline";
    parameter Integer maxDegree domain [1,25] default 8;
    parameter Integer maxSegments domain [1,10000] default 100;
  }
  algorithm {
    operation restrictGeometry;
  }
}
