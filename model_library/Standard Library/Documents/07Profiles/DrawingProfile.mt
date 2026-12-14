MT DrawingProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "draw"; }
  naturalLanguage {
    summary "The profile of a drawing document: its sheets, views, dimensions, notes and title block, so a drawing reads and checks the same way everywhere.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
