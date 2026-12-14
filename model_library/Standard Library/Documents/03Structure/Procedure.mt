MT Procedure {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "procedure"; }
  naturalLanguage {
    summary "A titled part of a document that holds steps done in order.";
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
