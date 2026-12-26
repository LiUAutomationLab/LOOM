MT FlowAnalysis {
  descriptor { role Declaration; }
  about {
    summary "Predicts the flow around or through a design and the forces it causes.";
    concepts {
      Analysis.FlowAnalysis;
    }
  }

  parameters {
    parameter String regime domain ["internal", "external"] default "external";
    parameter Speed velocity domain [0 m/s, 1000 m/s] default 10 m/s;
  }

  engineering {
    module Simulation.Interfaces.AnalysisModel model;
    module Simulation.Interfaces.AnalysisResult result;
    module Simulation.Interfaces.ResultQuantity quantity;
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
    expose interface quantity.contract as quantityPort cardinality [0, 256];
  }

}
