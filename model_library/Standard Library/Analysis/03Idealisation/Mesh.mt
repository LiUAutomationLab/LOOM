MT Mesh {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "How a design is divided into elements for a numerical analysis.";
    concepts {
      Analysis.Mesh;
    }
  }

  configuration {
    parameter String elementType domain ["beam", "shell", "solid", "mixed"] default "solid";
    parameter Length targetSize domain [0.000001 m, 1000 m] default 0.02 m;
    parameter Integer order domain [1, 2] default 2;
  }

  engineering {
    module Analysis.Interfaces.AnalysisModel model;
    require interface model.contract as modelPort cardinality [1, 1];
  }

}
