MT StitchSurfaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Sews surfaces that together close a volume into a solid facing outwards: the top, bottom and sides of a hull, a duct closed with caps. Refused, with the count of open edges, when they leave a gap wider than the tolerance."; useWhen "Use it to sew separate surfaces into a closed solid; for an open joined surface use SewSurfaces."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter List<Surface> surfaces required;
    parameter Length tolerance domain [0.000000001 m,0.01 m] default 0.001 mm;
  }
  steps {
    operation stitchSurfaces;
  }
}
