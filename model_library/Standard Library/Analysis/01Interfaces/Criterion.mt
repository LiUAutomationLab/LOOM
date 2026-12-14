MT Criterion {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries a limit a result is checked against, and how it is compared.";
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
