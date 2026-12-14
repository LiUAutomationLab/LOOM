MT MeshFromSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A solid as a mesh of triangles (a tessellation), for the mesh tools or to export as triangles: size is the most a triangle may lie off the true surface, angle the most neighbouring triangles may turn. The mesh is closed, so it can be combined, reduced, smoothed, remeshed, cut and turned back into a solid."; useWhen "Use it to bring a solid into the mesh tools, for example to combine it with a scanned mesh or to reduce it to fewer triangles for a light model."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Solid solid required;
    parameter Length size domain [0.000001 m,1 m] default 0.001 m;
    parameter Angle angle domain [1 deg,90 deg] default 20 deg;
  }
  algorithm {
    operation meshFromSolid;
  }
}
