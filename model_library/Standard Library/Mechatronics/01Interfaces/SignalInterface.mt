MT SignalInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one signal between two elements: what it means, its type and its range.";
    concepts {
      Interfaces.MechatronicsInterface;
    }
  }

  contract {
    interface SignalInterface contract {
      field String quantity optional;
      field String signalType optional;
      field String unit optional;
    }
  }

}
