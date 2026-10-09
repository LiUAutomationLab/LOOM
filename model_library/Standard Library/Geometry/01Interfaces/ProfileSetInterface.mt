MT ProfileSetInterface {
  naturalLanguage {
    summary "Carries an ordered variable-length collection of closed profiles and their reference planes.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.ClosedProfile;
      Geometry.Plane;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface ProfileSet contract {
      field ProfilePlaneCollection profiles placeholder profilePlanes(
        profilePlane(rectangleProfile(1 m, 1 m), planeAt(XY, 0 m)),
        profilePlane(rectangleProfile(0.5 m, 0.5 m), planeAt(XY, 1 m))
      );
    }



  }

}

