MT InternationalStandard extends Documents.Types.Standards.Standard {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "norm"; family ""; catalogue ""; }
  about {
    summary "A standard issued by an international body such as ISO or IEC.";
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
