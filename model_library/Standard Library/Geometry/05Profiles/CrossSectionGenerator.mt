MT CrossSectionGenerator {
  naturalLanguage {
    summary "Transforms any supplied closed profile into a positioned and scaled cross-section.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Profile profile cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Real scaleX source configuration.scaleX;
    value Real scaleY source configuration.scaleY;
    value Length offsetX source configuration.offsetX;
    value Length offsetY source configuration.offsetY;
    value Length offsetZ source configuration.offsetZ;
    value Angle rotation source configuration.rotation;
    output Profile crossSection;
    expose Plane transformedPlane source geometry.transformedPlane;
  }

  configuration {
    parameter Real scaleX domain [0.001, 1000] default 1;
    parameter Real scaleY domain [0.001, 1000] default 1;
    parameter Length offsetX domain [-1000 m, 1000 m] default 0 m;
    parameter Length offsetY domain [-1000 m, 1000 m] default 0 m;
    parameter Length offsetZ domain [-1000 m, 1000 m] default 0 m;
    parameter Angle rotation domain [-360 deg, 360 deg] default 0 deg;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.ProfilePlaneInterface source;
    module Geometry.Interfaces.ProfilePlaneInterface resultInterface;
    require interface source.contract as sourcePort cardinality [1, 1];
    expose interface resultInterface.contract as crossSectionPort cardinality [0, 64];
    output ClosedProfile crossSection {
      requires {
        sourcePort;
      }
      realization auto;
    }
    output Plane transformedPlane {
      requires {
        sourcePort;
      }
      realization auto;
    }


    operation transformProfile;
    arguments {
      profile = source.contract.profile;
      plane = source.contract.plane;
      scaleX = configuration.scaleX;
      scaleY = configuration.scaleY;
      offset = vector3D(
        configuration.offsetX,
        configuration.offsetY,
        configuration.offsetZ
      );
      rotation = configuration.rotation;
      anchor = profileAnchor(source.contract.profile);
    }
    bindings {
      resultInterface.contract.profile = crossSection;
      resultInterface.contract.plane = transformedPlane;
    }

  }

}

