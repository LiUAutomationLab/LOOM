MT Decision extends Documents.Acts.Act {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L3"; family "13"; keyword "decision"; }
  naturalLanguage {
    summary "A choice made, with its state: proposed, accepted or rejected.";
    concepts {
      Documents.Act;
      SPS.Core.Act;
    }
  }

  engineering {
    module Documents.Interfaces.CitableUnit unit;
    expose interface unit.contract as citable cardinality [1, 1];
  }

}
