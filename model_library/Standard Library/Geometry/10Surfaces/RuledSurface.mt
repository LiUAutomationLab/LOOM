MT RuledSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A ruled surface between two curves: straight lines join each point of one to the matching point of the other (a developable panel, a strake between two section lines)."; useWhen "Use it to create a surface where straight lines connect two separate curves, such as a strake between two section lines."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Curve curveA required;
    parameter Curve curveB required;
  }
  algorithm {
    operation ruledSurface;
  }
}
