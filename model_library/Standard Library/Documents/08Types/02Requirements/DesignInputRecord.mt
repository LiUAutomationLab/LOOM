MT DesignInputRecord extends Documents.Profiles.FormProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "form"; family ""; catalogue ""; }
  naturalLanguage {
    summary "The design inputs agreed for a project, recorded and signed.";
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
