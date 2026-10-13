MT FurnitureProductionExample {
  naturalLanguage {
    summary "Declares an illustrative robotic furniture assembly cell.";
    concepts {
      Production.Example;
    }
  }

  configuration {
    parameter Integer robotCount domain [1, 100] default 2;
    parameter Real targetUnitsPerHour domain [0, 10000] default 20;
  }

  implementation mock {
    productClass = "Examples.Engineering.Furniture.Table";
    robotClass = "Production.Robots.Robot";
    robotCount = configuration.robotCount;
    targetUnitsPerHour = configuration.targetUnitsPerHour;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
