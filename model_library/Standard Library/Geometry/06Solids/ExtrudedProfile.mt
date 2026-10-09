MT ExtrudedProfile {
  naturalLanguage {
    summary "Creates a solid by extruding an input closed profile normal to its reference plane.";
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

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.ProfilePlaneInterface section;
    module Geometry.Interfaces.SolidInterface resultInterface;
    require interface section.contract as sectionPort cardinality [1, 1];
    expose interface resultInterface.contract as solidPort cardinality [0, 64];
    output Solid solid {
      requires {
        sectionPort;
      }
      realization auto;
    }


    operation extrudeProfile;
    arguments {
      profile = section.contract.profile;
      plane = section.contract.plane;
      distance = configuration.distance;
    }
    bindings {
      resultInterface.contract.solid = solid;
    }

  }

}
