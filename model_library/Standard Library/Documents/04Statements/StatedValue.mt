MT StatedValue {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L2"; keyword "value"; }
  naturalLanguage {
    summary "A value a document states, with its role: computed, nominal, cited, measured or asserted.";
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
