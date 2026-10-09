MT SolidInterface {
  naturalLanguage {
    summary "Carries one solid geometric body as a connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface Solid contract {
      field Solid solid placeholder boxSolid(1 m, 1 m, 1 m);
    }



  }

}

