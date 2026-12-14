MT Unresolved {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L2"; }
  naturalLanguage {
    summary "What could not be read, with a typed reason, kept rather than guessed.";
    concepts {
      Documents.Statement;
      SPS.Core.Unresolved;
    }
  }

  engineering {
    module Documents.Interfaces.CitableUnit unit;
    module Documents.Interfaces.SupportedStatement statement;
    expose interface unit.contract as citable cardinality [1, 1];
    expose interface statement.contract as supported cardinality [1, 1];
  }

}
