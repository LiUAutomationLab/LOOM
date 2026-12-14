MT ListProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "list"; }
  naturalLanguage {
    summary "Rows of the same kind: BOMs, registers, datasheets.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
