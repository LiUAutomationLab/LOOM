MT BooleanUnion {
  descriptor { version "0.4"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joins a target body and one or more tool bodies into one solid (add); faces they share merge."; useWhen "Use it to merge a target solid with one or more tool solids into a single body, combining their volumes."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
    parameter List<Solid> tools default [];
    parameter String bodies domain ["one solid", "keep all"] default "one solid";
  }
  algorithm {
    operation booleanUnion;
  }
}
