MT MailThread extends Documents.Profiles.ConversationProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "conv"; family ""; catalogue ""; }
  naturalLanguage {
    summary "Mail messages on one subject, with what each quotes.";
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
