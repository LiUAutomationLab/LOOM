MT CodeBlock {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "code"; }
  about {
    summary "Lines of code or a command, shown as written, in a fixed-width font, with the language they are in.";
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
