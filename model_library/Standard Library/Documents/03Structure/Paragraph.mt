MT Paragraph {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "paragraph"; }
  naturalLanguage {
    summary "A run of text that describes, without prescribing.";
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
