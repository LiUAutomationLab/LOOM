MT BodyCount {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "How many separate solid bodies a part has (a cut that splits it, or bodies made apart and kept as one part)."; useWhen "Use it to count the separate solid bodies inside a single part, such as after a cut splits the geometry."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Integer count;
  }
  configuration {
    parameter Solid solid required;
  }
  algorithm {
    operation bodyCount;
  }
}
