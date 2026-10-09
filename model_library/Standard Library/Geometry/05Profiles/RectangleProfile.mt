MT RectangleProfile {
  naturalLanguage {
    summary "Creates a rectangular closed profile anchored at an input point on an input plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Point anchorPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length width source configuration.width;
    value Length height source configuration.height;
    output Profile profile;
  }

  configuration {
    parameter Length width domain [0.001 m, 1000 m] default 1 m;
    parameter Length height domain [0.001 m, 1000 m] default 1 m;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointPlaneInterface anchor;
    module Geometry.Interfaces.ProfilePlaneInterface resultInterface;
    require interface anchor.contract as anchorPort cardinality [1, 1];
    expose interface resultInterface.contract as profilePort cardinality [0, 64];
    output ClosedProfile profile {
      requires {
        anchorPort;
      }
      realization auto;
    }


    operation rectangleProfile;
    arguments {
      corner = anchor.contract.point;
      plane = anchor.contract.plane;
      width = configuration.width;
      height = configuration.height;
    }
    bindings {
      resultInterface.contract.profile = profile;
      resultInterface.contract.plane = anchor.contract.plane;
    }

  }

}
