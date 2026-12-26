MT PageBreak {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "pagebreak"; }
  about {
    summary "On paper, what follows starts on a new page.";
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
