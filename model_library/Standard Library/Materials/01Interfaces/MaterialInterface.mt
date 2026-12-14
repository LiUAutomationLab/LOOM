MT MaterialInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one material, named by its grade, as a connection contract.";
    concepts {
      Interfaces.MaterialInterface;
    }
  }

  contract {
    interface MaterialInterface contract {
      field String grade optional;
      field String standard optional;
      field String condition optional;
    }
  }

}
