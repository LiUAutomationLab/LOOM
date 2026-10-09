MT ProfilePlaneInterface {
  naturalLanguage {
    summary "Carries one closed profile and its reference plane as a composite connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.ClosedProfile;
      Geometry.Plane;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface ProfilePlane contract {
      field ClosedProfile profile placeholder rectangleProfile(1 m, 1 m);
      field Plane plane placeholder standardPlane(XY);
    }



  }

}

