MT FEMAnalysis {
  naturalLanguage {
    summary "Defines a finite-element analysis request against an approved product revision.";
    aliases {
      "finite element analysis";
    }
    concepts {
      Analysis.FEM;
    }
  }

  configuration {
    parameter String analysisType default "StaticStructural";
    parameter Real targetElementSize domain [0.000001, 1000] default 0.02;
    parameter String solver default "Default";
  }

  implementation mock {
    operation = "runFEM";
    analysisType = configuration.analysisType;
    targetElementSize = configuration.targetElementSize;
    solver = configuration.solver;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
