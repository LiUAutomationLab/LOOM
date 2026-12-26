MT StaticAnalysis {
  descriptor { role Declaration; }
  about {
    summary "Predicts the deformation and stress of a design under steady loads.";
    concepts {
      Analysis.StaticAnalysis;
    }
  }

  parameters {
    parameter String method domain ["beam", "frame", "finite element", "hand calculation"] default "finite element";
    parameter Boolean nonlinear default false;
  }

  engineering {
    module Simulation.Interfaces.AnalysisModel model;
    module Simulation.Interfaces.AnalysisResult result;
    module Simulation.Interfaces.ResultQuantity quantity;
    module Simulation.Idealisation.Mesh mesh;                  // how the design was cut up: beams (pieces per member) or solid cubes
    module Simulation.Materials.MaterialModel materialModel;   // today always linear elastic
    module Simulation.Loads.LoadCase loadCase;
    module Simulation.Supports.Support support;                // one per support of the case
    module Simulation.Loads.Load load;                         // one per load of the case
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
    expose interface quantity.contract as quantityPort cardinality [0, 256];
  }

}
