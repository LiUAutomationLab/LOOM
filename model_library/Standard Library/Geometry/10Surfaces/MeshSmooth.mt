MT MeshSmooth {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Smooths a mesh, as the mesh smooth of other CAD programs: Taubin smoothing, a shrink step then an inflate step in every pass, so noise and facets go while the overall size and volume stay. passes is how many times; strength (0 to 1) how much each pass moves the points. Open edges of an open mesh stay where they are."; useWhen "Use it to take the noise off a scanned mesh or the facets off a coarse one before reducing, remeshing or turning it into a solid."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface mesh required;
    parameter Integer passes domain [1,200] default 10;
    parameter Real strength domain [0.01,1] default 0.5;
  }
  algorithm {
    operation meshSmooth;
  }
}
