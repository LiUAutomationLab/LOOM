MT ProfilePlaneInterface {
  naturalLanguage {
    summary "Carries one closed profile and its reference plane as a composite connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.ClosedProfile;
      Geometry.Plane;
    }
  }

  geometryObjects {
    interface ProfilePlane contract {
      field ClosedProfile profile placeholder rectangleProfile(1 m, 1 m);
      field Plane plane placeholder standardPlane(XY);
    }
  }
  geometryMethods {

  }
}

