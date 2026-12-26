MT MeshFill {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The holes of a mesh closed by smooth patches that curve like the mesh round them, so a scan becomes a closed mesh. most leaves holes longer round than that open (0 fills them all)."; useWhen "Use it on a scan before smoothing it, turning it into a solid or fitting a SubD body over it."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Surface mesh required;
    parameter Length most domain [0 m,10 m] default 0 m;
  }
  steps {
    operation meshFillHoles;
  }
}
