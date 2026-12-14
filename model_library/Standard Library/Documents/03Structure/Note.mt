MT Note {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "note"; }
  naturalLanguage {
    summary "Text that explains other text and holds no provision of its own.";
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
