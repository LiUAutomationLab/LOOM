MT FilletLaw {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Fillet with a radius law: the radius runs through radii, spread evenly from the start of each edge to its end (two values make a taper, three or more a swell or a waist), and shape sets the blend cross-section (rational is a true circular arc; quasi-angular and polynomial are approximations Open CASCADE offers for hard blends). Edges are chosen by selector (see Fillet) and narrowed by at, points near them. Setbacks at corners are not offered: Open CASCADE has no setback for its fillets. positions, when given, says where along each edge each radius holds, one per radius, from 0 (the start of the edge) to 1 (its end), instead of spread evenly: [0, 0.2, 1] keeps the swell near the start."; useWhen "Use it to round edges where the radius follows a specific profile defined by multiple values, like a swell or waist."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Length> radii required;
    parameter String shape domain ["rational", "quasi-angular", "polynomial"] default "rational";
    parameter String selector default "all";
    parameter List<Point> at default [];
    parameter List<Real> positions default [];
  }
  algorithm {
    operation filletLaw;
  }
}
