MT MirrorSolid {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Mirrors a solid across a plane: give plane (for example Origin.YZ or a plane of your own), or a point and the normal (nx, ny, nz) of the plane through it; a plane, when given, is used instead of the point and normal. By default the output is only the mirror image, so join it to the original with a Union; with keepOriginal true the output is the solid and its mirror image joined in one solid (they must touch or overlap, as a half-part modelled against its plane of symmetry does). Use it for left/right symmetric parts; Mirror feature copies a hole, cut or boss onto the same body instead."; useWhen "Use it to create a symmetrical copy of a solid across a plane, for example to make the left fork from the right."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Point point source configuration.point optional;
    value Real nx source configuration.nx;
    value Real ny source configuration.ny;
    value Real nz source configuration.nz;
    value Plane plane source configuration.plane optional;
    value Boolean keepOriginal source configuration.keepOriginal;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point point optional;
    parameter Real nx default 0; parameter Real ny default 1; parameter Real nz default 0;
    parameter Plane plane optional;
    parameter Boolean keepOriginal default false;
  }
  algorithm {
    operation mirrorSolid;
    arguments { solid = inputs.solid; point = inputs.point; normal = [inputs.nx, inputs.ny, inputs.nz]; plane = inputs.plane; keepOriginal = inputs.keepOriginal; }
  }
}
