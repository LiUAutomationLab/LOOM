MT NormalProjectProfile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Every loop of a closed profile (a sketch, sketch text) projected onto the faces of a solid along their normals: lettering or an outline wrapped onto a curved face, for split lines and decals. face is a point on the one face to project onto (unset: every face of the solid). A direction dx, dy, dz projects along it instead, as a shadow falls (0, 0, 0: along the normals)."; useWhen "Use it to wrap a closed profile, like lettering or an outline, onto a solid's faces along their normals."; }
  outputs {
    value ClosedProfile profile source parameters.profile;
    value Solid solid source parameters.solid;
    value Point face source parameters.face optional;
    value Real dx source parameters.dx;
    value Real dy source parameters.dy;
    value Real dz source parameters.dz;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  parameters {
    parameter ClosedProfile profile required;
    parameter Solid solid required;
    parameter Point face optional;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
  }
  steps {
    operation normalProjectProfile;
  }
}
