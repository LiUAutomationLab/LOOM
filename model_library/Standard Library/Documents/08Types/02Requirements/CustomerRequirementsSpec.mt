MT CustomerRequirementsSpec extends Documents.Profiles.NormativeProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "norm"; family ""; catalogue ""; }
  naturalLanguage {
    summary "What the customer requires of the product.";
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
