MT MeshCombine {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joins, cuts or intersects closed meshes, as the mesh combine of other CAD programs: how union joins the tool meshes to the target, difference cuts them from it, intersection keeps what they share. The meshes must be closed and manifold (InsertMesh shows whether a file is watertight; MeshFromSolid always is). Exact on the triangles (manifold3d)."; useWhen "Use it to join or cut scanned or downloaded meshes, or a mesh and a solid made into a mesh, without turning them into solids first."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface target required;
    parameter Surface tool optional;
    parameter List<Surface> tools default [];
    parameter String how domain ["union", "difference", "intersection"] default "union";
  }
  algorithm {
    operation meshCombine;
  }
}
