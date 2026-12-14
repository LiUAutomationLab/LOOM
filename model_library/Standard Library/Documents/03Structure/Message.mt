MT Message {
  descriptor { role Declaration; spsMapping "placeholder"; layer "L1"; keyword "message"; }
  naturalLanguage {
    summary "One message of a conversation, with its sender, recipients, date and the text it quotes.";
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
