MT TraceabilityMatrix extends Documents.Profiles.WorksheetProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "worksheet"; family ""; catalogue ""; }
  naturalLanguage {
    summary "Which requirement is met by which design element and verified by which test.";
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
