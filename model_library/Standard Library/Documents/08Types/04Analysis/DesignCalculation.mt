MT DesignCalculation extends Documents.Profiles.CalculationProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "calc"; family ""; catalogue ""; }
  naturalLanguage {
    summary "A calculation that shows a design meets a requirement.";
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
