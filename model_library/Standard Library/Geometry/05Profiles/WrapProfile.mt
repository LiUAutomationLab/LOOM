MT WrapProfile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A closed profile made ready to wrap round the cylinder face of solid under it (Emboss and Engrave use it for wrap): projected along its plane normal onto the face, an outline stretches where the face turns away; here every point is first drawn in toward the middle (to R sin(u / R) for a point u across the plane) so that once projected it lands at its true length round the face. The profile must lie on a plane touching the cylinder (holding its axis direction) and reach less than a quarter of the way round; inner loops (holes) are kept."; useWhen "Use it to project a flat closed profile onto a cylindrical face, preparing it for Emboss or Engrave operations."; }
  methodSignature {
    values configuration;
    output ClosedProfile profile;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
  }
  algorithm {
    operation wrapProfile;
  }
}
