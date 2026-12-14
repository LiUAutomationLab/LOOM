MT FilletSetback {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Fillets the edges that meet at a corner (three or more) with radius, and sets the corner blend back along each edge by setback: the corner becomes one smooth patch, tangent to the faces round it, instead of the usual small rolling-ball corner. Pick the corner with at. The setback must be larger than the radius (1.5 to 3 times works best)."; useWhen "Use it to round a corner where three or more edges meet, blending the patch back along each edge by a setback distance."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at default [];
    parameter Length radius domain [0.00001 m,1 m] default 5 mm;
    parameter Length setback domain [0.00001 m,1 m] default 10 mm;
  }
  algorithm {
    operation filletSetback;
  }
}
