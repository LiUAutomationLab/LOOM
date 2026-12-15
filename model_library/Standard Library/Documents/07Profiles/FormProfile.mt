MT FormProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "form"; }
  about {
    summary "A document of fields filled in: requests, orders, inspection forms.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
