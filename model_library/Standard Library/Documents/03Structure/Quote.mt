MT Quote {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "quote"; }
  about {
    summary "Words taken as they were written elsewhere, with where they come from.";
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
