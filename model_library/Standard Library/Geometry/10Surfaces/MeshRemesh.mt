MT MeshRemesh {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Remeshes a closed mesh to an even density: triangles are split until no edge is longer than length, so long thin triangles become even ones (smoothing and later edits then work evenly). The mesh must be closed and manifold."; useWhen "Use it before smoothing or sculpting a mesh whose triangles are long and uneven, such as a mesh made from a solid."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface mesh required;
    parameter Length length domain [0.000001 m,10 m] default 0.005 m;
  }
  algorithm {
    operation meshRemesh;
  }
}
