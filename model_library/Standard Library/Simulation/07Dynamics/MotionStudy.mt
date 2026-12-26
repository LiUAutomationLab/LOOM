MT MotionStudy {
  descriptor { role Declaration; }
  about {
    summary "Predicts how a mechanism moves under its joints, drives and contacts.";
    concepts {
      Analysis.MotionStudy;
    }
  }

  parameters {
    parameter String kind domain ["drop", "sweep", "motors", "clashes", "graphs", "swept", "forces"] default "drop";
    parameter String joint default "";
    parameter Time duration domain [0.1 s, 30 s] default 3 s;
    parameter Time timeStep domain [0.000001 s, 10 s] default 0.001 s;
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
