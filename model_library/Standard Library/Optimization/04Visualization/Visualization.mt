MT Visualization {
  descriptor { role Declaration; }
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

}
