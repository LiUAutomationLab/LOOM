MT FirmwareConfiguration extends Documents.Profiles.ModelProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "model"; family ""; catalogue ""; }
  naturalLanguage {
    summary "The settings a piece of firmware is released with: parameter values, versions and the hardware they belong to, as one controlled document.";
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
