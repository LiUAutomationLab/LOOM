MT IdentityLink {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L3"; keyword "identity"; basis "resolved rejected"; }
  naturalLanguage {
    summary "Whether two names mean the same thing, with its state: candidate (may be the same, not yet shown), resolved (shown to be the same) or rejected (shown to be different things), and the basis it is known on.";
    concepts {
      Documents.Context;
      SPS.Core.IdentityLink;
    }
  }

}
