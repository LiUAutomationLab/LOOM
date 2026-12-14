MT NarrativeProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "narr"; }
  naturalLanguage {
    summary "A document that tells and explains: reports, descriptions.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
