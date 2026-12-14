MT ImportBrep {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads a solid from an Open CASCADE BREP file kept inside the model library (.brep): exact, every curve and surface as Open CASCADE holds it. MT Studio writes BREP files in metres."; useWhen "Use it to read a solid from a .brep file; for .step use ImportStep, for .igs use ImportIges."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["m", "mm", "cm", "in", "ft"] default "m";
    parameter String bodies domain ["one", "all"] default "one";
  }
  algorithm {
    operation importBrep;
  }
}
