MT ChangeOrder extends Documents.Profiles.FormProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "form"; family ""; catalogue ""; effectivity "required"; act "authority signed effective"; }
  naturalLanguage {
    summary "The order that makes a change, with what it applies to and from when.";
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
