MT MultiSectionSurface {
  naturalLanguage {
    summary "Creates a surface between two section profiles, controlled by two guide curves.";
    aliases {
      "multi-section surface";
      "guided surface";
    }
    concepts {
      Geometry.Surface;
    }
  }

  methodSignature {
    input Profile startProfile cardinality [1, 1];
    input Profile endProfile cardinality [1, 1];
    input Curve guideA cardinality [1, 1];
    input Curve guideB cardinality [1, 1];
    output Surface surface;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.ProfilePlaneInterface section1;
    module Geometry.Interfaces.ProfilePlaneInterface section2;
    module Geometry.Interfaces.CurveInterface guide1;
    module Geometry.Interfaces.CurveInterface guide2;
    module Geometry.Interfaces.SurfaceInterface resultInterface;
    require interface section1.contract as startProfilePort cardinality [1, 1];
    require interface section2.contract as endProfilePort cardinality [1, 1];
    require interface guide1.contract as guideAPort cardinality [1, 1];
    require interface guide2.contract as guideBPort cardinality [1, 1];
    expose interface resultInterface.contract as surfacePort cardinality [0, 64];
    output Surface surface {
      requires {
        startProfilePort;
        endProfilePort;
        guideAPort;
        guideBPort;
      }
      realization auto;
    }


    operation multiSectionSurface;
    arguments {
      startProfile = section1.contract.profile;
      endProfile = section2.contract.profile;
      guideA = guide1.contract.curve;
      guideB = guide2.contract.curve;
    }
    bindings {
      resultInterface.contract.surface = surface;
    }

  }

}
