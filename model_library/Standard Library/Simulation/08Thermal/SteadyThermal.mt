MT SteadyThermal {
  descriptor { role Declaration; }
  about {
    summary "Predicts the temperature field of a design at steady state: Analysis > Thermal, and the thermal.steady check.";
    concepts {
      Simulation.Thermal;
    }
  }

  parameters {
    parameter Temperature ambientTemperature default 20 degC;
  }

  engineering {
    module Simulation.Interfaces.AnalysisModel model;
    module Simulation.Interfaces.AnalysisResult result;
    module Simulation.Interfaces.ResultQuantity quantity;
    module Simulation.Idealisation.Mesh mesh;                  // the cubes of the run
    module Simulation.Materials.MaterialModel materialModel;   // linear, conductivity from the material library
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
    expose interface quantity.contract as quantityPort cardinality [0, 256];
  }

}
