MT MaterialFlowPort {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries the flow of parts between two production elements.";
    concepts {
      Interfaces.ProductionInterface;
    }
  }

  contract {
    interface MaterialFlowPort contract {
      field String part optional;
      field Real rate optional;
    }
  }

}
