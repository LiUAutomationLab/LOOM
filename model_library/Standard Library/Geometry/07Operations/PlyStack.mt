MT PlyStack {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A laminate on a surface: one line for each ply, name|material|thickness|angle, the first on the surface. You get one solid of the whole thickness with a ply table (area and mass of each ply; Export, Ply table). The angle is only written down: Drape ply lays one ply on the face with its shear and gives the flat shape to cut. A lay-up that differs from its two sides gets a warning."; useWhen "Use it to keep the lay-up, thickness and mass of a composite part together."; }
  outputs {
    output Solid solid;
    output Mass mass;
    output Length thickness;
  }
  parameters {
    parameter Surface surface required;
    parameter List<String> plies required;
    parameter String side domain ["normal", "reverse", "both"] default "normal";
  }
  steps {
    operation plyStack;
  }
}
