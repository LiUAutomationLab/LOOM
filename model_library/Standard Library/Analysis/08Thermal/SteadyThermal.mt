MT SteadyThermal {
  descriptor { role Declaration; }
  about {
    summary "Predicts the temperature field of a design at steady state.";
    concepts {
      Analysis.Thermal;
    }
  }

  parameters {
    parameter Real ambientTemperature default 20;
  }

  engineering {
    module Analysis.Interfaces.AnalysisModel model;
    module Analysis.Interfaces.AnalysisResult result;
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
  }

}
