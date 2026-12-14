MT MeshPlaneCut {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cuts a closed mesh with a plane and keeps one side, capped where it was cut so it stays closed: keep above keeps the side the plane normal points to, below the other. The mesh must be closed and manifold."; useWhen "Use it to cut a flat base on a scanned mesh, take a section of a mesh, or trim it to fit, keeping it closed."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface mesh required;
    parameter Plane plane required;
    parameter String keep domain ["above", "below"] default "above";
  }
  algorithm {
    operation meshPlaneCut;
  }
}
