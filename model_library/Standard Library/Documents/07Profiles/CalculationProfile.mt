MT CalculationProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "calc"; }
  naturalLanguage {
    summary "Values computed from others, step by step.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
