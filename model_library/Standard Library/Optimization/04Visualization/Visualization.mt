MT Visualization {
  naturalLanguage {
    summary "Defines how optimization histories and candidate trade-offs should be presented.";
    concepts {
      Optimization.Visualization;
    }
  }

  configuration {
    parameter String view default "ParetoFront";
    parameter Boolean showInfeasible default false;
  }

  implementation web {
    operation = "renderOptimizationView";
    view = configuration.view;
    showInfeasible = configuration.showInfeasible;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
