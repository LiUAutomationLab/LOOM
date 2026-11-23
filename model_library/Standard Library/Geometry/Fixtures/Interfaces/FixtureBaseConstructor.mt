MT FixtureBaseConstructor {
  descriptor { role Interface; }
  contract { interface Method construct {
    input Point minimum; input Point maximum; input Length top;
    output List<Solid> solids;
  } }
}
