MT SolidSetInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries a variable-length collection of solids as one composite geometric connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  contract {
    interface SolidSet contract {
      field SolidCollection solids placeholder solids(boxSolid(1 m, 1 m, 1 m));
    }
  }

}
