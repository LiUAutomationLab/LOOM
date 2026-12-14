MT ResourceInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries a resource a step needs: a machine, tool, fixture or person, and for how long.";
    concepts {
      Interfaces.ProductionInterface;
    }
  }

  contract {
    interface ResourceInterface contract {
      field String resource optional;
      field Real time optional;
    }
  }

}
