MT SpecialCharacteristicsList extends Documents.Profiles.ListProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "list"; family ""; catalogue ""; }
  naturalLanguage {
    summary "Characteristics that need special control in production.";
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
