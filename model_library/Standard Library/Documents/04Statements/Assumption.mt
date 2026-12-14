MT Assumption {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L2"; keyword "assumption"; }
  naturalLanguage {
    summary "What is taken as true without being shown.";
    concepts {
      Documents.Statement;
      SPS.Core.Interpretation;
    }
  }

  engineering {
    module Documents.Interfaces.CitableUnit unit;
    module Documents.Interfaces.SupportedStatement statement;
    expose interface unit.contract as citable cardinality [1, 1];
    expose interface statement.contract as supported cardinality [1, 1];
  }

}
