MT AnalysisResult {
  descriptor { role Interface; }
  about {
    summary "Carries the run an analysis comes from, its status and a short text of its main values; each value with its unit is a ResultQuantity beside it.";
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
