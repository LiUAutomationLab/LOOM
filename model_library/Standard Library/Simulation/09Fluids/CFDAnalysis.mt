MT CFDAnalysis {
  descriptor { role Declaration; }
  about {
    summary "Defines a computational-fluid-dynamics analysis request against an approved product revision (planned: nothing runs it yet).";
    aliases {
      "computational fluid dynamics";
    }
    concepts {
      Analysis.CFD;
    }
  }

  parameters {
    parameter String flowRegime default "Incompressible";
    parameter Speed referenceVelocity domain [0 m/s, 10000 m/s] default 10 m/s;
    parameter String turbulenceModel default "kOmegaSST";
  }

  implementation mock {
    operation = "runCFD";
    flowRegime = parameters.flowRegime;
    referenceVelocity = parameters.referenceVelocity;
    turbulenceModel = parameters.turbulenceModel;
  }

}
