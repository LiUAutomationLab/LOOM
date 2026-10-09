MT AircraftProductionExample {
  naturalLanguage {
    summary "Declares an illustrative production-system study for aircraft assembly.";
    concepts {
      Production.Example;
    }
  }

  configuration {
    parameter Integer stationCount domain [1, 1000] default 12;
    parameter Real targetUnitsPerMonth domain [0, 10000] default 30;
  }

  implementation mock {
    productClass = "Engineering.Examples.Aircraft.Aircraft";
    stationCount = configuration.stationCount;
    targetUnitsPerMonth = configuration.targetUnitsPerMonth;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
