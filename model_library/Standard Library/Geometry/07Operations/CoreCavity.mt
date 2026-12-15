MT CoreCavity {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The two halves of a mould for a part: a block margin clear of the part on every side (its sides along the parting plane's normal, the pull direction) is split by the parting plane, and the part is taken out of each half. cavity is the half the plane's normal points to, core the other; the part's shape is left hollow in both, and the two together are the block less the part. Put the plane through the part's widest outline."; useWhen "Use it to create the two mould halves from a part, a parting plane, and a margin."; }
  outputs {
    output Solid core;
    output Solid cavity;
  }
  parameters {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Length margin domain [0.000001 m,10 m] default 10 mm;
  }
  steps {
    operation coreCavity;
  }
}
