MT FaceFrame {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Carries a solid between a local frame and the frame of a picked face, so a feature written for a +Z face stands on any face: at is a pick on a face of part (the solid, when part is not given). The local frame is at x, y, z with +Z up; the face frame is at the pick with +Z along the face outward normal, its X the face plane's level direction turned spin about the normal. inverse false moves local to face, true face to local. With no pick (at empty) the solid passes through unchanged. Boss and Snap hook use it for their at option."; useWhen "Use it to position a solid on any face using local coordinates, rather than laying it flat on the build plate."; }
  outputs {
    value Solid solid source parameters.solid;
    value Solid part source parameters.part optional;
    value List<Point> at source parameters.at;
    value Length x source parameters.x;
    value Length y source parameters.y;
    value Length z source parameters.z;
    value Angle spin source parameters.spin;
    value Boolean inverse source parameters.inverse;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Solid part optional;
    parameter List<Point> at default [];
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
    parameter Boolean inverse default false;
  }
  steps {
    operation faceFrame;
  }
}
