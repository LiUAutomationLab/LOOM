MT ClosedProfile {
  naturalLanguage {
    summary "Builds a closed profile from a variable-length ordered collection of connected boundary curves.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Curve boundaryCurves cardinality [1, *];
    output Profile profile;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.CurveSetInterface boundary;
    module Geometry.Interfaces.ProfilePlaneInterface resultInterface;
    require interface boundary.contract as boundaryPort cardinality [1, 1];
    expose interface resultInterface.contract as profilePort cardinality [0, 64];
    output ClosedProfile profile {
      requires {
        boundaryPort;
      }
      realization auto;
    }


    operation createClosedProfile;
    arguments {
      curves = collect(
        boundary.contract.curves[i],
        i = 1..count(boundary.contract.curves)
      );
    }
    bindings {
      resultInterface.contract.profile = profile;
      resultInterface.contract.plane = fittedPlane(profile);
    }

  }

}
