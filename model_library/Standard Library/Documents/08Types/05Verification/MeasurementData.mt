MT MeasurementData extends Documents.Profiles.ListProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "list"; family ""; catalogue ""; }
  naturalLanguage {
    summary "Measured values as recorded: what was measured, on which part, with which instrument, and the readings.";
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
