MT Fuselage {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage {
    summary "Parametric three-station fuselage with conical nose and tail and a wing mount point.";
    concepts { Geometry.Profile; Geometry.GeometryCollection; }
  }
  methodSignature {
    value Length noseLength source configuration.noseLength;
    value Length bodyLength source configuration.bodyLength;
    value Length tailLength source configuration.tailLength;
    value Length bodyRadius source configuration.bodyRadius;
    value Ratio frontRadiusRatio source configuration.frontRadiusRatio;
    value Ratio rearRadiusRatio source configuration.rearRadiusRatio;
    output GeometryCollection classGeometry;
    expose Point wingMount source geometry.wingMount;
  }
  configuration {
    parameter Length noseLength domain [0.5 m, 20 m] default 3 m;
    parameter Length bodyLength domain [1 m, 40 m] default 10 m;
    parameter Length tailLength domain [0.5 m, 20 m] default 4 m;
    parameter Length bodyRadius domain [0.2 m, 8 m] default 1.25 m;
    parameter Ratio frontRadiusRatio domain [0.1, 1] default 0.85;
    parameter Ratio rearRadiusRatio domain [0.1, 1] default 0.65;
  }
  geometry {
    frame CoordinateFrame localFrame {
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    object GeometricAssembly classGeometry {
      origin Derived; state Resolved;
      members [frontRing, midRing, rearRing,
               noseTop, noseBottom, noseRight, noseLeft,
               frontMidTop, frontMidBottom, frontMidRight, frontMidLeft,
               midRearTop, midRearBottom, midRearRight, midRearLeft,
               tailTop, tailBottom, tailRight, tailLeft, wingMount];
    }

    module Geometry.Points.PointXYZ noseTip { x = 0 m; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ frontCenter { x = configuration.noseLength; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ midCenter { x = configuration.noseLength + configuration.bodyLength / 2; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ rearCenter { x = configuration.noseLength + configuration.bodyLength; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ tailTip { x = configuration.noseLength + configuration.bodyLength + configuration.tailLength; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ wingMount {
      x = configuration.noseLength + configuration.bodyLength * 0.25;
      y = configuration.bodyRadius * configuration.frontRadiusRatio;
      z = 0 m;
    };

    module Geometry.Planes.PlaneThroughPointNormal frontPlane { point = geometry.frontCenter; nx = 1; ny = 0; nz = 0; };
    module Geometry.Planes.PlaneThroughPointNormal midPlane { point = geometry.midCenter; nx = 1; ny = 0; nz = 0; };
    module Geometry.Planes.PlaneThroughPointNormal rearPlane { point = geometry.rearCenter; nx = 1; ny = 0; nz = 0; };
    module Geometry.Profiles.CircleProfile frontRing {
      centerPoint = geometry.frontCenter; plane = geometry.frontPlane;
      radius = configuration.bodyRadius * configuration.frontRadiusRatio;
    };
    module Geometry.Profiles.CircleProfile midRing {
      centerPoint = geometry.midCenter; plane = geometry.midPlane; radius = configuration.bodyRadius;
    };
    module Geometry.Profiles.CircleProfile rearRing {
      centerPoint = geometry.rearCenter; plane = geometry.rearPlane;
      radius = configuration.bodyRadius * configuration.rearRadiusRatio;
    };

    module Geometry.Points.PointOffset frontTop { referencePoint = geometry.frontCenter; dx = 0 m; dy = 0 m; dz = configuration.bodyRadius * configuration.frontRadiusRatio; };
    module Geometry.Points.PointOffset frontBottom { referencePoint = geometry.frontCenter; dx = 0 m; dy = 0 m; dz = -configuration.bodyRadius * configuration.frontRadiusRatio; };
    module Geometry.Points.PointOffset frontRight { referencePoint = geometry.frontCenter; dx = 0 m; dy = configuration.bodyRadius * configuration.frontRadiusRatio; dz = 0 m; };
    module Geometry.Points.PointOffset frontLeft { referencePoint = geometry.frontCenter; dx = 0 m; dy = -configuration.bodyRadius * configuration.frontRadiusRatio; dz = 0 m; };
    module Geometry.Points.PointOffset midTop { referencePoint = geometry.midCenter; dx = 0 m; dy = 0 m; dz = configuration.bodyRadius; };
    module Geometry.Points.PointOffset midBottom { referencePoint = geometry.midCenter; dx = 0 m; dy = 0 m; dz = -configuration.bodyRadius; };
    module Geometry.Points.PointOffset midRight { referencePoint = geometry.midCenter; dx = 0 m; dy = configuration.bodyRadius; dz = 0 m; };
    module Geometry.Points.PointOffset midLeft { referencePoint = geometry.midCenter; dx = 0 m; dy = -configuration.bodyRadius; dz = 0 m; };
    module Geometry.Points.PointOffset rearTop { referencePoint = geometry.rearCenter; dx = 0 m; dy = 0 m; dz = configuration.bodyRadius * configuration.rearRadiusRatio; };
    module Geometry.Points.PointOffset rearBottom { referencePoint = geometry.rearCenter; dx = 0 m; dy = 0 m; dz = -configuration.bodyRadius * configuration.rearRadiusRatio; };
    module Geometry.Points.PointOffset rearRight { referencePoint = geometry.rearCenter; dx = 0 m; dy = configuration.bodyRadius * configuration.rearRadiusRatio; dz = 0 m; };
    module Geometry.Points.PointOffset rearLeft { referencePoint = geometry.rearCenter; dx = 0 m; dy = -configuration.bodyRadius * configuration.rearRadiusRatio; dz = 0 m; };

    module Geometry.Curves.TwoPointLine noseTop { startPoint = geometry.noseTip; endPoint = geometry.frontTop; };
    module Geometry.Curves.TwoPointLine noseBottom { startPoint = geometry.noseTip; endPoint = geometry.frontBottom; };
    module Geometry.Curves.TwoPointLine noseRight { startPoint = geometry.noseTip; endPoint = geometry.frontRight; };
    module Geometry.Curves.TwoPointLine noseLeft { startPoint = geometry.noseTip; endPoint = geometry.frontLeft; };
    module Geometry.Curves.TwoPointLine frontMidTop { startPoint = geometry.frontTop; endPoint = geometry.midTop; };
    module Geometry.Curves.TwoPointLine frontMidBottom { startPoint = geometry.frontBottom; endPoint = geometry.midBottom; };
    module Geometry.Curves.TwoPointLine frontMidRight { startPoint = geometry.frontRight; endPoint = geometry.midRight; };
    module Geometry.Curves.TwoPointLine frontMidLeft { startPoint = geometry.frontLeft; endPoint = geometry.midLeft; };
    module Geometry.Curves.TwoPointLine midRearTop { startPoint = geometry.midTop; endPoint = geometry.rearTop; };
    module Geometry.Curves.TwoPointLine midRearBottom { startPoint = geometry.midBottom; endPoint = geometry.rearBottom; };
    module Geometry.Curves.TwoPointLine midRearRight { startPoint = geometry.midRight; endPoint = geometry.rearRight; };
    module Geometry.Curves.TwoPointLine midRearLeft { startPoint = geometry.midLeft; endPoint = geometry.rearLeft; };
    module Geometry.Curves.TwoPointLine tailTop { startPoint = geometry.rearTop; endPoint = geometry.tailTip; };
    module Geometry.Curves.TwoPointLine tailBottom { startPoint = geometry.rearBottom; endPoint = geometry.tailTip; };
    module Geometry.Curves.TwoPointLine tailRight { startPoint = geometry.rearRight; endPoint = geometry.tailTip; };
    module Geometry.Curves.TwoPointLine tailLeft { startPoint = geometry.rearLeft; endPoint = geometry.tailTip; };

    output GeometryCollection classGeometry { realization auto; }
    operation compositePointLine;
  }
}
