MT CitableUnit {
  descriptor { role Interface; spsMapping "placeholder"; layer "L1"; }
  about {
    summary "Carries anything in a document with an anchor that can be cited and reviewed.";
    concepts {
      Interfaces.DocumentInterface;
      SPS.Core.Unit;
    }
  }

  contract {
    interface CitableUnit contract {
      field String document optional;
      field String anchor optional;
      field String reviewState optional;
    }
  }

}
