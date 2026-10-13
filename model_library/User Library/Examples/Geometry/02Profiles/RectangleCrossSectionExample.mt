MT RectangleCrossSectionExample {
  naturalLanguage {
    summary "Demonstrates a rectangular profile transformed about a fixed anchor point and plane.";
    concepts {
      Geometry.Example;
      Geometry.ClosedProfile;
    }
  }

  configuration {
    parameter Length positionX domain [-10 m, 10 m] default 0 m;
    parameter Length positionY domain [-10 m, 10 m] default 0 m;
    parameter Length positionZ domain [-10 m, 10 m] default 0 m;
    parameter Length width domain [0.01 m, 20 m] default 3 m;
    parameter Length height domain [0.01 m, 20 m] default 2 m;
    parameter Real scaleX domain [0.1, 10] default 1;
    parameter Real scaleY domain [0.1, 10] default 1;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointPlaneInterface anchor;
    output ClosedProfile profile {
      realization auto;
    }


    module Geometry.Points.PointXYZ anchorPoint;
    module Geometry.Planes.StandardPlane basePlane;
    module Geometry.Profiles.RectangleProfile rectangle;
    module Geometry.Profiles.CrossSectionGenerator crossSection;
    bindings {
      anchorPoint.x = configuration.positionX;
      anchorPoint.y = configuration.positionY;
      anchorPoint.z = configuration.positionZ;
      anchor.contract.point = anchorPoint.point;
      anchor.contract.plane = basePlane.plane;
      rectangle.width = configuration.width;
      rectangle.height = configuration.height;
      rectangle.anchor.contract.point = anchor.contract.point;
      rectangle.anchor.contract.plane = anchor.contract.plane;
      crossSection.scaleX = configuration.scaleX;
      crossSection.scaleY = configuration.scaleY;
      crossSection.source.contract.profile = rectangle.profile;
      crossSection.source.contract.plane = basePlane.plane;
      profile = crossSection.crossSection;
    }

  }


}
