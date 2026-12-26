MT Footnote {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "footnote"; }
  about {
    summary "A note at the foot of the page, cited from the text by its name.";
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
