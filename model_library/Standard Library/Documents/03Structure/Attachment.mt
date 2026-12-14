MT Attachment {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "attachment"; }
  naturalLanguage {
    summary "A file carried with a document or message, named by its hash.";
    concepts {
      Documents.Structure;
      SPS.Core.Unit;
    }
  }

  engineering {
    module Documents.Interfaces.CitableUnit unit;
    expose interface unit.contract as citable cardinality [1, 1];
  }

}
