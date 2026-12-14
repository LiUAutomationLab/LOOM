MT RemoveBody {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Remove body: a multi-body result (a split, a cut through, copies kept together) without the bodies the points in at name (the body each point lies in, or the nearest). The bodies are only left out of this result: the features that made them stay, so deleting the Remove brings them back. mode keep turns it round (Keep body): only the bodies the points name are kept and every other body is left out."; useWhen "Use it to delete specific bodies from a multi-body solid, identifying which ones to remove by points on them."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String mode domain ["remove", "keep"] default "remove";
  }
  algorithm {
    operation removeBodies;
  }
}
