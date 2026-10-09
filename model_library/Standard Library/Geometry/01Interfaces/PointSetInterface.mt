MT PointSetInterface {
  naturalLanguage {
    summary "Carries an ordered variable-length collection of points as one geometric connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Point3D;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface PointSet contract {
      field PointCollection points placeholder points(
        point3D(0 m, 0 m, 0 m),
        point3D(0.5 m, 0.2 m, 0 m),
        point3D(1 m, 0 m, 0 m)
      );
    }



  }

}

