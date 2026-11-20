MT BooleanUnion {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Fuse two touching or overlapping native solids into one checked closed solid. Disconnected results are rejected."; }
  methodSignature {
    input Solid target source configuration.target;
    input Solid tool source configuration.tool;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool required;
  }
  algorithm {
    operation booleanUnion;
    arguments { target = inputs.target; tool = inputs.tool; }
  }
}
