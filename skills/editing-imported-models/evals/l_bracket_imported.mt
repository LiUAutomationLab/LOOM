MT LBracketImported {
  descriptor { usage Template; }
  about { summary "An L-bracket read straight from a supplier's STEP file (l_bracket.step): an exact body with no features, sketches or parameters."; }
  outputs {
    output Solid solid source steps.bracket.solid;
  }
  parameters { }
  steps {
    module Geometry.Import.ImportStep bracket;
    bracket.path = "User Library/Task/l_bracket.step";
  }
}
