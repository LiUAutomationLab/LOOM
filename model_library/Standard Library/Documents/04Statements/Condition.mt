MT Condition {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L2"; }
  naturalLanguage {
    summary "A statement that says when another statement applies: a state, a load case or a phase that switches a requirement or instruction on.";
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
