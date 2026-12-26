MT MirrorSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The mirror image of a surface across a plane: give plane (for example Origin.YZ), or a point and the normal (nx, ny, nz) of the plane through it. join sews the surface and its image into one surface along the edge they share in the plane: the surface must end in the mirror plane, and where it does not reach the plane square to it the two halves meet at a crease, which is said."; useWhen "Use it to draw half of a symmetric product, such as a shell, a hull or a helmet, and get the whole; for a solid use MirrorSolid."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Surface surface required;
    parameter Plane plane optional;
    parameter Point point optional;
    parameter Real nx default 0;
    parameter Real ny default 1;
    parameter Real nz default 0;
    parameter Boolean join default false;
  }
  steps {
    operation mirrorSurface;
  }
}
