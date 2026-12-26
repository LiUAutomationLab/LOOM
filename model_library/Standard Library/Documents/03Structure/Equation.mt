MT Equation {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "equation"; }
  about {
    summary "A formula with its symbols and their units.";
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
