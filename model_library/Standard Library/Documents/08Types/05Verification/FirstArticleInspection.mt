MT FirstArticleInspection extends Documents.Profiles.FormProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "form"; family ""; catalogue ""; }
  naturalLanguage {
    summary "The full check of the first parts made, against the drawing.";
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
