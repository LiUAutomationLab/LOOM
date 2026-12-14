MT SimulationReport extends Documents.Profiles.NarrativeProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "narr"; family ""; catalogue ""; }
  naturalLanguage {
    summary "What a simulation was, what it found and what it means.";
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
