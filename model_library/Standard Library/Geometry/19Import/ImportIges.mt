MT ImportIges {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads a solid from an IGES file kept inside the model library (.igs or .iges). IGES files often hold only surfaces: they are sewn into a solid when they close one. The file is repaired on the way in. unit file (the default) trusts the unit the file declares; m or mm say what its numbers are, for a file that declares them wrongly."; useWhen "Use it to read a solid from an IGES file (.igs or .iges) inside the model library."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["file", "m", "mm"] default "file";
    parameter String bodies domain ["one", "all"] default "one";
  }
  algorithm {
    operation importIges;
  }
}
