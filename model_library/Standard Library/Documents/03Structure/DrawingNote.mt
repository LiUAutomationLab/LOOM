MT DrawingNote {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; }
  naturalLanguage {
    summary "A note on a drawing, tied to the views or features it applies to.";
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
