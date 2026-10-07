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
    productClass = "Engineering.Examples.Furniture.Table";
    robotClass = "Production.Robots.Robot";
    targetUnitsPerHour = configuration.targetUnitsPerHour;
  }
}
