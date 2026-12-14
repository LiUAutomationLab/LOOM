MT NormalProjectProfile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Every loop of a closed profile (a sketch, sketch text) projected onto the faces of a solid along their normals: lettering or an outline wrapped onto a curved face, for split lines and decals. face is a point on the one face to project onto (unset: every face of the solid). A direction dx, dy, dz projects along it instead, as a shadow falls (0, 0, 0: along the normals)."; useWhen "Use it to wrap a closed profile, like lettering or an outline, onto a solid's faces along their normals."; }
  methodSignature {
    value ClosedProfile profile source configuration.profile;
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
    parameter ClosedProfile profile required;
    parameter Solid solid required;
    parameter Point face optional;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
  }
  algorithm {
    operation normalProjectProfile;
  }
}
