MT ShutOffMould {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The two halves of a mould for a part with openings. Every opening of the part is closed with a patch on its edge (a shut-off), and the mould block is split by the parting plane and the patches: the steel inside an open box goes with the core, also when the box has holes in it. openingEdges takes one click on a sharp edge of each opening that runs over more than one face, such as a window round a corner. pins says which half the steel in a through hole goes with. A warning gives the area that keeps the mould from opening (a side hole, an undercut): take that steel out with Side core."; useWhen "Use it for a part with holes through its walls. For a part without openings Core and cavity is enough."; }
  outputs {
    output Solid core;
    output Solid cavity;
  }
  parameters {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Length margin domain [0.000001 m,10 m] default 10 mm;
    parameter List<Point> openingEdges default [];
    parameter String pins domain ["core", "cavity"] default "core";
  }
  steps {
    operation shutOffHoles;
  }
}
