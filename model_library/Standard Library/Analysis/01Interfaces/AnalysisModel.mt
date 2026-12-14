MT AnalysisModel {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries what an analysis is about: the design revision, its parameters and its idealisation.";
    concepts {
      Interfaces.AnalysisInterface;
    }
  }

  contract {
    interface AnalysisModel contract {
      field String design optional;
      field String revision optional;
      field String idealisation optional;
    }
  }

}
