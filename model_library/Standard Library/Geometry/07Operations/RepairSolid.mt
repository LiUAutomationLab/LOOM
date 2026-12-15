MT RepairSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Repairs a solid that Open CASCADE finds invalid, for example one imported from another program: closes small gaps, fixes face orientation and tolerances, and merges sliver faces. A solid that is already valid comes out unchanged. tolerance is how large a gap may be closed (default 1 micrometre)."; useWhen "Use it to fix a solid that Open CASCADE flags as invalid, such as one imported from another program."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Length tolerance domain [0.0000001 m,0.001 m] default 0.000001 m;
  }
  steps {
    operation repairSolid;
  }
}
