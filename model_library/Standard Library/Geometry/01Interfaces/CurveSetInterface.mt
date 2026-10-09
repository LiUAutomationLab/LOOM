MT CurveSetInterface {
  naturalLanguage {
    summary "Carries an ordered variable-length collection of boundary or guide curves.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Curve;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface CurveSet contract {
      field CurveCollection curves placeholder curves(
        line3D(point3D(0 m, 0 m, 0 m), point3D(1 m, 0 m, 0 m)),
        line3D(point3D(1 m, 0 m, 0 m), point3D(1 m, 1 m, 0 m)),
        line3D(point3D(1 m, 1 m, 0 m), point3D(0 m, 1 m, 0 m)),
        line3D(point3D(0 m, 1 m, 0 m), point3D(0 m, 0 m, 0 m))
      );
    }



  }

}

