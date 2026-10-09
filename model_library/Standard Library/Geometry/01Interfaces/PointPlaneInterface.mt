MT PointPlaneInterface {
  naturalLanguage {
    summary "Carries a point and reference plane as one composite geometric connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Point3D;
      Geometry.Plane;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface PointPlane contract {
      field Point3D point placeholder point3D(0 m, 0 m, 0 m);
      field Plane plane placeholder standardPlane(XY);
    }



  }

}

