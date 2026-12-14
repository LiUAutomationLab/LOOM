MT List {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "list"; }
  naturalLanguage {
    summary "A list in a document: items in a given order (steps, ranked items) or as a set where order does not matter.";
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
