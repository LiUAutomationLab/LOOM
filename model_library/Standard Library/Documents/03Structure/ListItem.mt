MT ListItem {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "item"; }
  naturalLanguage {
    summary "One item of a list in a document, with its text and its place in the list.";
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
