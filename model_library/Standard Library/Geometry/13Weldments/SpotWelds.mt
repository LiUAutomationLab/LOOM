MT SpotWelds {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Spot welds or clinch points in a row along a flange: click the straight edge of the flange (edge, on solid) and the other sheets it lies on (others). The points stand edgeDistance in from the edge, pitch apart and centred on it; count 0 fits as many as the edge takes. At every point two or more sheets must touch. Each point is a thin round mark on the clicked sheet with no mass; Weld table lists them with the parts they join and Weld points gives their places as a table."; useWhen "Use it to join sheets that lie on each other; for a corner between plates use WeldBeadAtFaces."; }
  outputs {
    output List<Solid> welds;
    output Integer count;
  }
  parameters {
    parameter Solid solid required;
    parameter Point edge required;
    parameter List<Solid> others required;
    parameter String kind domain ["spot weld", "clinch"] default "spot weld";
    parameter Length diameter domain [0.001 m,0.03 m] default 5 mm;
    parameter Length pitch domain [0.001 m,1 m] default 30 mm;
    parameter Length edgeDistance domain [0.001 m,0.2 m] default 10 mm;
    parameter Integer count domain [0,500] default 0;
  }
  steps {
    operation spotWelds;
  }
}
