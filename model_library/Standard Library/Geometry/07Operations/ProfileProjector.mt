MT ProfileProjector {
  naturalLanguage {
    summary "Projects a closed profile onto a supplied target surface.";
    concepts {
      Geometry.ClosedProfile;
      Geometry.Surface;
    }
  }

  methodSignature {
    input Profile profile cardinality [1, 1];
    input Plane sourcePlane cardinality [1, 1];
    input Surface targetSurface cardinality [1, 1];
    value ProjectionDirection direction source configuration.direction;
    output Profile projectedProfile;
  }

  configuration {
    parameter ProjectionDirection direction default NormalToProfile;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.ProfilePlaneInterface source;
    module Geometry.Interfaces.SurfaceInterface target;
    module Geometry.Interfaces.ProfilePlaneInterface resultInterface;
    require interface source.contract as sourcePort cardinality [1, 1];
    require interface target.contract as targetPort cardinality [1, 1];
    expose interface resultInterface.contract as projectedProfilePort cardinality [0, 64];
    output ClosedProfile projectedProfile {
      requires {
        sourcePort;
        targetPort;
      }
      realization auto;
    }


    operation projectProfile;
    arguments {
      profile = source.contract.profile;
      sourcePlane = source.contract.plane;
      targetSurface = target.contract.surface;
      direction = configuration.direction;
    }
    bindings {
      resultInterface.contract.profile = projectedProfile;
      resultInterface.contract.plane = fittedPlane(projectedProfile);
    }

  }

}

