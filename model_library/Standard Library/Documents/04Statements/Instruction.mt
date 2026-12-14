MT Instruction {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L2"; }
  naturalLanguage {
    summary "A statement that tells someone what to do: one action in a procedure, a work instruction or a maintenance step.";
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
