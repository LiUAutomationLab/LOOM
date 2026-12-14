MT Standard extends Documents.Profiles.NormativeProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "norm"; family ""; catalogue ""; }
  naturalLanguage {
    summary "A document that sets rules for a class of things, by consensus or by authority.";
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
