MT ConversationProfile extends Documents.Profiles.Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; profile "conv"; decisions "proposed only"; }
  naturalLanguage {
    summary "Messages between people: mail threads, minutes.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

}
