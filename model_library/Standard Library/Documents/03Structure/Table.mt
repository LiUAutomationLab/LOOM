MT Table {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "table"; }
  naturalLanguage {
    summary "Cells along axes, with a signature that says how the table is read, and its marks.";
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
