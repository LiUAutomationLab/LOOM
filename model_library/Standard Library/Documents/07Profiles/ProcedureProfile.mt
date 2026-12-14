MT ProcedureProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "proc"; }
  naturalLanguage {
    summary "A document of steps in order: work instructions, test procedures.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
