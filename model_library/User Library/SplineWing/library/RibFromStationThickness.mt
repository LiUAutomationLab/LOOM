MT RibFromStationThickness {
  descriptor { usage Template; }
  naturalLanguage { summary "Typed Loop adapter. Each item is the ordered Length pair [station, thickness]; the shared context is the actual wing solid. Named local values make the pair explicit."; }
  methodSignature {
    input List<Length> item source configuration.item;
    input Solid context source configuration.context;
    output Solid result source algorithm.rib.solid;
  }
  configuration {
    parameter List<Length> item required;
    parameter Solid context required;
  }
  algorithm {
    check count(inputs.item) == 2;
    let Length station = inputs.item[0];
    let Length thickness = inputs.item[1];
    module SplineWing.library.Rib rib;
    rib.wing = inputs.context;
    rib.station = algorithm.station;
    rib.thickness = algorithm.thickness;
  }
}
