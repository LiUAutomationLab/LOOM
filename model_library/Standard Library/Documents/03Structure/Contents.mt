MT Contents {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "contents"; }
  about {
    summary "The table of contents: the sections, tables and figures of the document, with their numbers.";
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
