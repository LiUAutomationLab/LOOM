MT SweepSections {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Multi-section sweep and sweep laws (Open CASCADE pipe shell): a solid along a path through several profiles, each used where it is drawn (draw them square to the path along it: the first at its start, the last at its end), the section changing smoothly from one to the next. With one profile, scales and law scale it along the path instead: law linear runs from the first scale to the last, s-curve does the same but flat at both ends (a smooth neck), smooth passes through every scale spread evenly along the path. orientation follow turns the sections with the path; fixed keeps their direction."; useWhen "Use it to create a solid along a path where the cross-section changes shape at specific points along the route."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve path required;
    parameter List<ClosedProfile> profiles required;
    parameter List<Real> scales default [];
    parameter String law domain ["linear", "s-curve", "smooth"] default "linear";
    parameter String orientation domain ["follow", "fixed"] default "follow";
  }
  algorithm {
    operation sweepSections;
  }
}
