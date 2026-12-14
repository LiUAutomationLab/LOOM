MT BooleanDifference {
  descriptor { version "0.4"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts one or more tool bodies out of a target body (subtract): pockets, holes and clearances made by solids."; useWhen "Use it to remove material from a solid using other solids, creating pockets or holes, unlike Union which adds or Intersection which keeps overlap."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
    parameter String bodies domain ["one solid", "keep all"] default "one solid";
    parameter List<Solid> tools default [];
  }
  algorithm {
    operation booleanDifference;
  }
}
