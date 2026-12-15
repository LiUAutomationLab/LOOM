MT AnalysisResult {
  descriptor { role Interface; }
  about {
    summary "Carries the values an analysis returns, with units, and the run they came from.";
    concepts {
      Interfaces.AnalysisInterface;
    }
  }

  contract {
    interface AnalysisResult contract {
      field String run optional;
      field String status optional;
      field String quantities optional;
    }
  }

}
