MT FEMAnalysis {
  descriptor { role Declaration; }
  about {
    summary "Defines a finite-element analysis request against an approved product revision.";
    aliases {
      "finite element analysis";
    }
    concepts {
      Analysis.FEM;
    }
  }

  parameters {
    parameter String analysisType default "StaticStructural";
    parameter Real targetElementSize domain [0.000001, 1000] default 0.02;
    parameter String solver default "Default";
  }

  implementation mock {
    operation = "runFEM";
    analysisType = parameters.analysisType;
    targetElementSize = parameters.targetElementSize;
    solver = parameters.solver;
  }

}
