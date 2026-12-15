MT LoftSurface {
  descriptor {
    version "0.4"; usage Template;  implementation Primitive;
  }
  about { summary "Open CASCADE loft through circles in the supplied order; ruled/open choices are explicit MT arguments."; useWhen "Use it to create a ruled surface through circles; for a smooth, non-ruled result use SmoothLoftSurface."; }
  outputs {
    value List<Profile> profiles source parameters.profiles;
    output Surface surface;
  }
  steps {
    operation loftSurface;
    arguments {
      profiles = inputs.profiles;
      ruled = true;
      solid = false;
    }
  }
  parameters {

    parameter List<Profile> profiles required;
  }
}
