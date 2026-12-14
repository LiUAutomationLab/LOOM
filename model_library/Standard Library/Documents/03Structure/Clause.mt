MT Clause {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "clause"; }
  naturalLanguage {
    summary "A numbered part of a normative document that holds its provisions.";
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
