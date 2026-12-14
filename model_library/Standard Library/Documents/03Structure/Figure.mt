MT Figure {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "figure"; }
  naturalLanguage {
    summary "A picture or drawing view with its caption.";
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
