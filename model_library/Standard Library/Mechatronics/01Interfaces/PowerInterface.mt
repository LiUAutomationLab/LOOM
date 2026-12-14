MT PowerInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries the power one element supplies to another: voltage, current, kind.";
    concepts {
      Interfaces.MechatronicsInterface;
    }
  }

  contract {
    interface PowerInterface contract {
      field Real voltage optional;
      field Real current optional;
      field String kind optional;
    }
  }

}
