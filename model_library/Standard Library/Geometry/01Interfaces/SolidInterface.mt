MT SolidInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one solid geometric body as a connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  contract {
    interface Solid contract {
      field Solid solid placeholder boxSolid(1 m, 1 m, 1 m);
    }
  }

}

