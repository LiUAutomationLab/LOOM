MT CircleProfile {
  naturalLanguage {
    summary "Creates a circular closed profile centered at an input point on an input plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Point centerPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length radius source configuration.radius;
    output Profile profile;
  }

  configuration {
    parameter Length radius domain [0.001 m, 500 m] default 0.5 m;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointPlaneInterface center;
    module Geometry.Interfaces.ProfilePlaneInterface resultInterface;
    require interface center.contract as centerPort cardinality [1, 1];
    expose interface resultInterface.contract as profilePort cardinality [0, 64];
    output ClosedProfile profile {
      requires {
        centerPort;
      }
      realization auto;
    }


    operation circleProfile;
    arguments {
      center = center.contract.point;
      plane = center.contract.plane;
      radius = configuration.radius;
    }
    bindings {
      resultInterface.contract.profile = profile;
      resultInterface.contract.plane = center.contract.plane;
    }

  }

}
