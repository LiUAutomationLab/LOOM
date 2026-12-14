MT Profile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L4"; }
  naturalLanguage {
    summary "How a document is built: which blocks it is made of and how it is read.";
    concepts {
      Documents.Profile;
      SPS.Core.Profile;
    }
  }

  engineering {
    module Documents.Interfaces.DocumentInterface document;
    expose interface document.contract as documentPort cardinality [1, 1];
  }

}
