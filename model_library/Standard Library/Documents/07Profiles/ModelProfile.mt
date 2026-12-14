MT ModelProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "model"; }
  naturalLanguage {
    summary "A model kept as a document: a configuration, a parameter file.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
