MT ImportDocument {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads the parts of a native document kept inside the model library (.xbf, the Open CASCADE XCAF file that Exchange > Native document writes): exact, in metres. bodies all keeps every part together as one multi-body part; one needs a file of exactly one solid."; useWhen "Use it to read a native .xbf document from the model library, for a STEP file use ImportStep."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["m", "mm", "cm", "in", "ft"] default "m";
    parameter String bodies domain ["one", "all"] default "all";
  }
  algorithm {
    operation importDocument;
  }
}
