MT NormalProjectCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A curve projected onto the faces of a solid along their normals (Open CASCADE normal projection): wrap a path or a line onto a curved surface. curve is the longest piece, length all of them together. face is a point on the one face to project onto (unset: every face of the solid). A direction dx, dy, dz projects along it instead, as a shadow falls (0, 0, 0: along the normals)."; useWhen "Wrap an open line or path onto a solid's face along its normals, for closed outlines use NormalProjectProfile."; }
  methodSignature {
    value Curve curve source configuration.curve;
    value Solid solid source configuration.solid;
    value Point face source configuration.face optional;
    value Real dx source configuration.dx;
    value Real dy source configuration.dy;
    value Real dz source configuration.dz;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  configuration {
    parameter Curve curve required;
    parameter Solid solid required;
    parameter Point face optional;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
  }
  algorithm {
    operation normalProjectCurve;
  }
}
