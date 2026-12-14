MT WorksheetProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "worksheet"; }
  naturalLanguage {
    summary "A table worked through row by row: FMEA, traceability matrix.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
