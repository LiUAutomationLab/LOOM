MT WorkInstruction extends Documents.Profiles.ProcedureProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "proc"; family ""; catalogue ""; }
  naturalLanguage {
    summary "How a worker does one production step: the parts, tools and actions in order, with checks and warnings.";
    concepts {
      Documents.Type;
      SPS.Core.Profile;
    }
  }

  engineering {
    module Documents.Interfaces.DocumentInterface document;
    expose interface document.contract as documentPort cardinality [1, 1];
  }

}
