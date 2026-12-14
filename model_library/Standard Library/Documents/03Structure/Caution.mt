MT Caution {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "caution"; }
  naturalLanguage {
    summary "Text that warns of damage to the product or equipment.";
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
