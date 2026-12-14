MT ChangeRequest extends Documents.Profiles.FormProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "form"; family ""; catalogue ""; }
  naturalLanguage {
    summary "A request to change a product or document, and why.";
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
