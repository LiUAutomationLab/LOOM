MT Approval extends Documents.Acts.Act {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L3"; family "13"; }
  naturalLanguage {
    summary "An act that accepts a document or a change.";
    concepts {
      Documents.Act;
      SPS.Core.Act;
    }
  }

  engineering {
    module Documents.Interfaces.CitableUnit unit;
    expose interface unit.contract as citable cardinality [1, 1];
  }

}
