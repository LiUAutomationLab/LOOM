MT SplineProfileExample {
  naturalLanguage {
    summary "Composes two edge points, upper and lower splines, and one closed profile without claiming a NACA definition.";
    concepts {
      Geometry.Example;
      Geometry.ClosedProfile;
    }
  }

  configuration {
    parameter Length chord domain [0.1 m, 20 m] default 2 m;
    parameter Length thickness domain [0.001 m, 5 m] default 0.24 m;
    parameter Real leadingEdgeTangencyStrength domain [0, 10] default 1;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output ClosedProfile profile {
      realization auto;
    }


    module Geometry.Points.PointXYZ leadingEdgePoint;
    module Geometry.Points.PointXYZ trailingEdgePoint;
    module Geometry.Curves.SplineCurve upperProfile;
    module Geometry.Curves.SplineCurve lowerProfile;
    module Geometry.Profiles.ClosedProfile closedProfile;
    bindings {
      leadingEdgePoint.x = 0 m;
      leadingEdgePoint.y = 0 m;
      leadingEdgePoint.z = 0 m;
      trailingEdgePoint.x = configuration.chord;
      trailingEdgePoint.y = 0 m;
      trailingEdgePoint.z = 0 m;
      upperProfile.splineInput.contract.points = points(
        leadingEdgePoint.point,
        point3D(0.3 * configuration.chord, 0.5 * configuration.thickness, 0 m),
        point3D(0.7 * configuration.chord, 0.2 * configuration.thickness, 0 m),
        trailingEdgePoint.point
      );
      upperProfile.splineInput.contract.startTangencyPlane = standardPlane(XY);
      upperProfile.splineInput.contract.startTangencyStrength = configuration.leadingEdgeTangencyStrength;
      lowerProfile.splineInput.contract.points = points(
        trailingEdgePoint.point,
        point3D(0.7 * configuration.chord, -0.2 * configuration.thickness, 0 m),
        point3D(0.3 * configuration.chord, -0.5 * configuration.thickness, 0 m),
        leadingEdgePoint.point
      );
      lowerProfile.splineInput.contract.endTangencyPlane = standardPlane(XY);
      lowerProfile.splineInput.contract.endTangencyStrength = configuration.leadingEdgeTangencyStrength;
      closedProfile.boundary.contract.curves = curves(
        upperProfile.spline,
        lowerProfile.spline
      );
      profile = closedProfile.profile;
    }

  }


}
