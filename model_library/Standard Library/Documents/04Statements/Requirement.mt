MT Requirement {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L2"; keyword "requirement"; }
  naturalLanguage {
    summary "What must be so: a prescribed statement with its modality and how it is verified.";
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
