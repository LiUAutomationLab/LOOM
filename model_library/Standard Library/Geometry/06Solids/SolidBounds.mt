MT SolidBounds {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Measure native axis-aligned bounds and return minimum and maximum points. This measures supplied topology; it does not choose construction extents."; }
  methodSignature { input Solid solid source configuration.solid; output Point minimum; output Point maximum; }
  configuration { parameter Solid solid required; }
  algorithm { operation solidBounds; arguments { solid = inputs.solid; } }
}
