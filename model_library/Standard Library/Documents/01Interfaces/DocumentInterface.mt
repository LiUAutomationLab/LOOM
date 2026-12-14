MT DocumentInterface {
  descriptor { role Interface; spsMapping "placeholder"; layer "L0"; }
  naturalLanguage {
    summary "Carries one document as a whole: its id, revision, profile and status.";
    concepts {
      Interfaces.DocumentInterface;
      SPS.Core.Document;
    }
  }

  contract {
    interface DocumentInterface contract {
      field String id optional;
      field String revision optional;
      field String profile optional;
      field String status optional;
    }
  }

}
