MT AnalysisModel {
  descriptor { role Interface; }
  about {
    summary "Carries what an analysis is about: the design, its revision (when the run was made), the parameter values it was run with (name = value; ...) and its idealisation.";
    concepts {
      Interfaces.AnalysisInterface;
    }
  }

  contract {
    interface AnalysisModel contract {
      field String design optional;
      field String revision optional;
      field String idealisation optional;
      field String parameters optional;
    }
  }

}
