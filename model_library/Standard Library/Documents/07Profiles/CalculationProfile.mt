MT CalculationProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "calc"; }
  about {
    summary "Values computed from others, step by step.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
