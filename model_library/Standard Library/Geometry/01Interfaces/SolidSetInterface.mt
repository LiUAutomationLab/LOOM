MT SolidSetInterface {
  naturalLanguage {
    summary "Carries a variable-length collection of solids as one composite geometric connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface SolidSet contract {
      field SolidCollection solids placeholder solids(boxSolid(1 m, 1 m, 1 m));
    }



  }

}
