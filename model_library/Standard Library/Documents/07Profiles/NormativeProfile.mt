MT NormativeProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "norm"; }
  naturalLanguage {
    summary "A document that prescribes: standards, specifications, requirements.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
