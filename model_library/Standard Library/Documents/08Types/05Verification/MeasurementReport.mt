MT MeasurementReport extends Documents.Types.Verification.TestReport {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "narr"; family ""; catalogue ""; }
  naturalLanguage {
    summary "Measured values of an item, against their limits.";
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
