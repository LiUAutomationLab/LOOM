MT ProcedureStep {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "step"; }
  naturalLanguage {
    summary "One step of a procedure, in its order: what to do, with what, and what must be true before and after.";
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
