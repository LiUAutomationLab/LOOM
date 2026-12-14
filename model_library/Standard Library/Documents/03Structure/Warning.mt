MT Warning {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "warning"; }
  naturalLanguage {
    summary "Text that warns of harm to people (injury or death) if an instruction is not followed, shown before the step it guards.";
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
