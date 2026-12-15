MT DocumentRegister extends Documents.Profiles.ListProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "list"; family ""; catalogue ""; }
  about {
    summary "The documents of a project, with their revisions and status.";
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
