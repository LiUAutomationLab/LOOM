MT FunctionBlockDiagram extends Documents.Profiles.ListProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "list"; family ""; catalogue ""; }
  naturalLanguage {
    summary "The functions of a product and what flows between them.";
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
