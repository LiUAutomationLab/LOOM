MT Governs {
  descriptor { role Interface; spsMapping "placeholder"; layer "L1"; }
  naturalLanguage {
    summary "Carries how a document constrains a model parameter: the clause, the parameter and the rule.";
    concepts {
      Interfaces.DocumentInterface;
      SPS.Core.Relation;
    }
  }

  contract {
    interface Governs contract {
      field String clause optional;
      field String parameter optional;
      field String rule optional;
    }
  }

}
