MT CompanyStandard extends Documents.Types.Standards.Standard {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "norm"; family ""; catalogue ""; }
  naturalLanguage {
    summary "A company's own design standard: rules and preferred values the company applies on top of national and international standards.";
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
