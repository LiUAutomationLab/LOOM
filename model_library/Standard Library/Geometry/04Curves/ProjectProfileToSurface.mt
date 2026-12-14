MT ProjectProfileToSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A sketch laid on a surface: every loop of a closed profile (drawn on a plane) projected onto a surface, along its normals or, with a direction dx, dy, dz, straight along it (as light casts a shadow: a hatch's outline drawn in plan and laid on the skin). The result is the curves on the surface, to split or trim it, to be cut by, or to measure. The profile must lie over the surface along the direction; what falls off its edge is lost."; useWhen "Use it to draw an outline or a cut line on a curved skin: sketch it flat, then project it onto the surface."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Surface surface required;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
  }
  algorithm {
    operation projectProfileToSurface;
  }
}
