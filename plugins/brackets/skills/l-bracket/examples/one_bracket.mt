// expected volume: 23000 mm3
MT OneBracketExample {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "One L bracket with its defaults: the plugin's check that the class builds."; }
  methodSignature {
    values configuration;
    output Solid bracket source algorithm.bracket.solid;
  }
  configuration {
  }
  algorithm {
    module Plugins.Brackets.LBracket bracket;
  }
}
