MT Definition {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; }
  naturalLanguage {
    summary "A term and what it means in this document.";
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
