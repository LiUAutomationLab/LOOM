MT ToleranceStackUp extends Documents.Profiles.CalculationProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "calc"; family ""; catalogue ""; }
  naturalLanguage {
    summary "How tolerances add up across parts to a fit or gap.";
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
