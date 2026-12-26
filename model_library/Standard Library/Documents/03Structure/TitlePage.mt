MT TitlePage {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "titlepage"; }
  about {
    summary "A cover page: the title, a line under it, the id, revision, status, date and owner, then a new page.";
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
