MT CoreCavity {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The two halves of a mould for a part: a block margin clear of the part on every side (its sides along the parting plane's normal, the pull direction) is split by the parting plane and the part itself into cells (Open CASCADE BOPAlgo_CellsBuilder). cavity is the half the plane's normal points to, core the other; the part's shape is left hollow in both. Put the plane through the part's widest outline."; useWhen "Use it to create the two mould halves from a part, a parting plane, and a margin."; }
  methodSignature {
    values configuration;
    output Solid core;
    output Solid cavity;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Length margin domain [0.000001 m,10 m] default 10 mm;
  }
  algorithm {
    operation coreCavity;
  }
}
