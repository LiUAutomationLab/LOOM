MT SmoothLoftSurface {
  descriptor {
    version "0.4"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Open CASCADE smooth (non-ruled) open loft through two or more circles in the supplied order. Use it where a ruled loft would show facets between sections, such as a nose or a tail cone."; useWhen "Use it to create a smooth, non-ruled surface through two or more circles in the supplied order."; }
  methodSignature {
    value List<Profile> profiles source configuration.profiles;
    output Surface surface;
  }
  algorithm {
    operation loftSurface;
    arguments {
      profiles = inputs.profiles;
      ruled = false;
      solid = false;
    }
  }
  configuration {

    parameter List<Profile> profiles required;
  }
}
