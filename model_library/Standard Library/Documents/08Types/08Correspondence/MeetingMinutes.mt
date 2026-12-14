MT MeetingMinutes extends Documents.Profiles.ConversationProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "conv"; family ""; catalogue ""; }
  naturalLanguage {
    summary "What a meeting said and decided, and who will do what.";
    concepts {
      Documents.Type;
      SPS.Core.Profile;
    }
  }

  engineering {
    module Documents.Interfaces.DocumentInterface document;
    expose interface document.contract as documentPort cardinality [1, 1];
  }

}
