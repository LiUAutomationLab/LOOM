MT Visualization {
  descriptor { role Declaration; }
  about {
    summary "Defines how optimization histories and candidate trade-offs should be presented.";
    concepts {
      Optimization.Visualization;
    }
  }

  parameters {
    parameter String view default "ParetoFront";
    parameter Boolean showInfeasible default false;
  }

  implementation web {
    operation = "renderOptimizationView";
    view = parameters.view;
    showInfeasible = parameters.showInfeasible;
  }

}
