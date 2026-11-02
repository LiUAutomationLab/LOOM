MT PointPairInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries an ordered start and end point as one composite geometric connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Point3D;
    }
  }

  contract {
    interface PointPair contract {
      field Point3D startPoint placeholder point3D(0 m, 0 m, 0 m);
      field Point3D endPoint placeholder point3D(1 m, 0 m, 0 m);
    }
  }

}

