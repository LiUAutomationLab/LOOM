MT SolidInterface {
  naturalLanguage {
    summary "Carries one solid geometric body as a connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  geometryObjects {
    interface Solid contract {
      field Solid solid placeholder boxSolid(1 m, 1 m, 1 m);
    }
  }
  geometryMethods {

  }
}

