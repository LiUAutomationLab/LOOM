MT AspectInterface {
  descriptor { role Interface; spsMapping "placeholder"; }
  naturalLanguage {
    summary "Carries one aspect of an object: which aspect (function, product, location) and its reference designation.";
    concepts {
      Interfaces.SystemsInterface;
      SPS.Core.Object;
    }
  }

  contract {
    interface AspectInterface contract {
      field String aspect optional;
      field String designation optional;
    }
  }

}
