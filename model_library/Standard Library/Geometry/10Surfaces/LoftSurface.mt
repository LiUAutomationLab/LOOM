MT LoftSurface {
  descriptor {
    version "0.4"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Open CASCADE loft through circles in the supplied order; ruled/open choices are explicit MT arguments."; useWhen "Use it to create a ruled surface through circles; for a smooth, non-ruled result use SmoothLoftSurface."; }
  methodSignature {
    value List<Profile> profiles source configuration.profiles;
    output Surface surface;
  }
  algorithm {
    operation loftSurface;
    arguments {
      profiles = inputs.profiles;
      ruled = true;
      solid = false;
    }
  }
  configuration {

    parameter List<Profile> profiles required;
  }
}
