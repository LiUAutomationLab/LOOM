MT PipeBranch {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A branch connection on a route at a station: distance along the route and angle round it (as Route station), a tee on the header with a branch of branchSize from the same standard. The branch table decides the connection: equal sizes a tee, a smaller branch a reducing tee, a branch no more than half the header an olet; a branch larger than the header is refused. The part number says which (TEE, REDUCING TEE or OLET with the sizes), the Branch table property records the pairing, and the solid has three ports, header1, header2 and branch, so runs connect to it with Port in. standard and size name the header (for example EN 10255 medium, DN50) and branchSize the branch (DN25)."; useWhen "Use it to add a branch pipe of a different size to a header at a specific distance and angle along a route."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve route required;
    parameter Length distance domain [0 m,100 m] default 0.5 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter String standard domain specNames("pipe_sizes", "optional") default "EN 10255 medium";
    parameter String size default "DN50";
    parameter String branchSize default "DN25";
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    operation pipeBranch;
  }
}
