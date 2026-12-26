MT ConvertMesh {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Makes a solid of a watertight mesh from InsertMesh: one face per triangle, sewn closed and facing outwards; with merge on, the triangles that lie in one plane are merged into one face (a scanned box comes back with six faces). Refused when the mesh has open edges. angle and tolerance set how far apart in angle and in distance neighbouring triangles may be and still merge into one face (0: only exactly flat ones). bodies all makes every closed piece of the mesh a body of its own (an assembly written as one STL); one needs a mesh of exactly one piece."; useWhen "Use it to turn a watertight mesh from InsertMesh into a solid, merging coplanar triangles into single faces."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Surface mesh required;
    parameter Boolean merge default true;
    parameter Angle angle domain [0 deg,30 deg] default 0 deg;
    parameter Length tolerance domain [0 m,0.01 m] default 0 m;
    parameter String bodies domain ["one", "all"] default "one";
  }
  steps {
    operation convertMesh;
  }
}
