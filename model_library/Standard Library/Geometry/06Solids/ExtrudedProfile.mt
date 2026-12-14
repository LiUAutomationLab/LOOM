MT ExtrudedProfile {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a solid by extruding an input closed profile normal to its reference plane."; useWhen "Use it to extrude a closed profile by a fixed distance normal to its plane, for a symmetric result use ExtrudeSymmetric.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Profile profile cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length distance source configuration.distance;
    output Solid solid;
  }

  configuration {
    parameter Length distance domain [-1000 m, 1000 m] default 1 m;
  }

  algorithm {
    operation extrudeProfile;
    arguments {
      profile = inputs.profile;
      plane = inputs.plane;
      distance = inputs.distance;
    }
  }

}
