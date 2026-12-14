MT RemoveSmallSolids {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Removes the crumbs from a part: every solid smaller than minimumSize cubed, as a cut that only just misses or an imported file can leave behind. The other solids are kept as they are; a part with no crumbs comes out unchanged. Inspect > Check > Repair report lists what it would remove."; useWhen "Use it to delete tiny solids left by a near-miss cut or import, keeping only material larger than a set size."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length minimumSize domain [0.000001 m,1 m] default 0.001 m;
  }
  algorithm {
    operation removeSmallSolids;
  }
}
