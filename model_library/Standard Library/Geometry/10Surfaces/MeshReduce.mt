MT MeshReduce {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Reduces a closed mesh to fewer triangles, staying within tolerance of the original surface (a scan or a fine tessellation made light). The mesh must be closed and manifold."; useWhen "Use it to make a heavy scanned or tessellated mesh lighter to show, combine or export, keeping its shape within a tolerance."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Surface mesh required;
    parameter Length tolerance domain [0.0000001 m,1 m] default 0.0005 m;
  }
  steps {
    operation meshReduce;
  }
}
