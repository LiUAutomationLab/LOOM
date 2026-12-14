MT MotionStudy {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Predicts how a mechanism moves under its joints, drives and contacts.";
    concepts {
      Analysis.MotionStudy;
    }
  }

  configuration {
    parameter String kind domain ["drop", "sweep"] default "drop";
    parameter String joint default "";
    parameter Time duration domain [0 s, 100000 s] default 1 s;
    parameter Time timeStep domain [0.000001 s, 10 s] default 0.001 s;
  }

  engineering {
    module Analysis.Interfaces.AnalysisModel model;
    module Analysis.Interfaces.AnalysisResult result;
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
  }

}
