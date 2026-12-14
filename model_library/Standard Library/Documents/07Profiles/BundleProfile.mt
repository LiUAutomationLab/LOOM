MT BundleProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "bundle"; }
  naturalLanguage {
    summary "Several documents released together as one.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
