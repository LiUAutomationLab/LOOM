MT CFDAnalysis {
  naturalLanguage {
    summary "Defines a computational-fluid-dynamics analysis request against an approved product revision.";
    aliases {
      "computational fluid dynamics";
    }
    concepts {
      Analysis.CFD;
    }
  }

  configuration {
    parameter String flowRegime default "Incompressible";
    parameter Real referenceVelocity domain [0, 10000] default 10;
    parameter String turbulenceModel default "kOmegaSST";
  }

  implementation mock {
    operation = "runCFD";
    flowRegime = configuration.flowRegime;
    referenceVelocity = configuration.referenceVelocity;
    turbulenceModel = configuration.turbulenceModel;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
