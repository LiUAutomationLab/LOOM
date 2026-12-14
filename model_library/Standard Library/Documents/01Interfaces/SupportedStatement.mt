MT SupportedStatement {
  descriptor { role Interface; spsMapping "placeholder"; layer "L2"; }
  naturalLanguage {
    summary "Carries a statement with its basis, its support in the source, and whose voice it is in.";
    concepts {
      Interfaces.DocumentInterface;
      SPS.Core.SupportBinding;
    }
  }

  contract {
    interface SupportedStatement contract {
      field String basis optional;
      field String support optional;
      field String voice optional;
    }
  }

}
