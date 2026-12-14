MT DocumentRecord {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L0"; }
  naturalLanguage {
    summary "A document as a whole: its id, title, origin and family.";
    concepts {
      Documents.Source;
      SPS.Core.Document;
    }
  }

  engineering {
    module Documents.Interfaces.DocumentInterface document;
    expose interface document.contract as documentPort cardinality [1, 1];
  }

}
