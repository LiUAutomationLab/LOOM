// expected volume: 23000 mm3
MT OneBracketExample {
  descriptor { version "0.1"; usage Instance; }
  about { summary "One L bracket with its defaults: the plugin's check that the class builds."; }
  outputs {
    output Solid bracket source steps.bracket.solid;
  }
  parameters {
  }
  steps {
    module Plugins.Brackets.LBracket bracket;
  }
}
