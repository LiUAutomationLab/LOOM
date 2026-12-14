MT Record {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; }
  naturalLanguage {
    summary "One row of a list or register (a part list, a test log, a change register), with a value per column.";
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
