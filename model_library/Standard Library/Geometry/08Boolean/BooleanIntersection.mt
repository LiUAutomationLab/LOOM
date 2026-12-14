MT BooleanIntersection {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Keeps only where a target body and one or more tool bodies overlap: the common volume."; useWhen "Use it to keep only the volume where a target solid and tool solids overlap, unlike Difference which removes the overlap."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
    parameter List<Solid> tools default [];
  }
  algorithm {
    operation booleanIntersection;
  }
}
