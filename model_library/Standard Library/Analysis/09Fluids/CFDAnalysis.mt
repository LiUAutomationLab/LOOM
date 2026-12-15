MT CFDAnalysis {
  descriptor { role Declaration; }
  about {
    summary "Defines a computational-fluid-dynamics analysis request against an approved product revision.";
    aliases {
      "computational fluid dynamics";
    }
    concepts {
      Analysis.CFD;
    }
  }

  parameters {
    parameter String flowRegime default "Incompressible";
    parameter Real referenceVelocity domain [0, 10000] default 10;
    parameter String turbulenceModel default "kOmegaSST";
  }

  implementation mock {
    operation = "runCFD";
    flowRegime = parameters.flowRegime;
    referenceVelocity = parameters.referenceVelocity;
    turbulenceModel = parameters.turbulenceModel;
  }

}
