MT PointPlaneInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries a point and reference plane as one composite geometric connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Point3D;
      Geometry.Plane;
    }
  }

  contract {
    interface PointPlane contract {
      field Point3D point placeholder point3D(0 m, 0 m, 0 m);
      field Plane plane placeholder standardPlane(XY);
    }
  }

}

