MT MirrorSolid {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Mirrors a solid across a plane: give plane (for example Origin.YZ or a plane of your own), or a point and the normal (nx, ny, nz) of the plane through it; a plane, when given, is used instead of the point and normal. By default the output is only the mirror image, so join it to the original with a Union; with keepOriginal true the output is the solid and its mirror image joined in one solid (they must touch or overlap, as a half-part modelled against its plane of symmetry does). Use it for left/right symmetric parts; Mirror feature copies a hole, cut or boss onto the same body instead."; useWhen "Use it to create a symmetrical copy of a solid across a plane, for example to make the left fork from the right."; }
  outputs {
    value Solid solid source parameters.solid;
    value Point point source parameters.point optional;
    value Real nx source parameters.nx;
    value Real ny source parameters.ny;
    value Real nz source parameters.nz;
    value Plane plane source parameters.plane optional;
    value Boolean keepOriginal source parameters.keepOriginal;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Point point optional;
    parameter Real nx default 0; parameter Real ny default 1; parameter Real nz default 0;
    parameter Plane plane optional;
    parameter Boolean keepOriginal default false;
  }
  steps {
    operation mirrorSolid;
    arguments { solid = inputs.solid; point = inputs.point; normal = [inputs.nx, inputs.ny, inputs.nz]; plane = inputs.plane; keepOriginal = inputs.keepOriginal; }
  }
}
