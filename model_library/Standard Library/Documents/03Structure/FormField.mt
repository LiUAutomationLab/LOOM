MT FormField {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; }
  naturalLanguage {
    summary "One field of a form: its label, value and who filled it.";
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
