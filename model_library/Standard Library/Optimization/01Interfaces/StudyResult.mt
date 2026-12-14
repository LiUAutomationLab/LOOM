MT StudyResult {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries every design run of a study, with its inputs, outputs and status.";
    concepts {
      Interfaces.OptimizationInterface;
    }
  }

  contract {
    interface StudyResult contract {
      field String runs optional;
      field String best optional;
      field String status optional;
    }
  }

}
