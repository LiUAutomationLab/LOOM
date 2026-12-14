MT Concession extends Documents.Profiles.FormProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "form"; family ""; catalogue ""; effectivity "required"; act "authority signed effective"; }
  naturalLanguage {
    summary "Permission to use or release something that does not meet its requirement.";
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
