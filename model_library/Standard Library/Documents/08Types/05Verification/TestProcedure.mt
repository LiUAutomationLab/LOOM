MT TestProcedure extends Documents.Profiles.ProcedureProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "proc"; family ""; catalogue ""; }
  naturalLanguage {
    summary "How a test is done, step by step: setup, actions, what to measure and the pass criteria.";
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
