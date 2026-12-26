MT Criterion {
  descriptor { role Interface; }
  about {
    summary "Carries a limit a result is checked against, and how it is compared: comparison is one of <=, >=, <, >, = (the brief and Optimise use the same words).";
    concepts {
      Interfaces.AnalysisInterface;
    }
  }

  contract {
    interface Criterion contract {
      field String quantity optional;
      field String comparison optional;
      field Real limit optional;
      field String unit optional;
    }
  }

}
