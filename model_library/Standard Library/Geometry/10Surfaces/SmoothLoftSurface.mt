MT SmoothLoftSurface {
  descriptor {
    version "0.4"; usage Template;  implementation Primitive;
  }
  about { summary "Open CASCADE smooth (non-ruled) open loft through two or more circles in the supplied order. Use it where a ruled loft would show facets between sections, such as a nose or a tail cone."; useWhen "Use it to create a smooth, non-ruled surface through two or more circles in the supplied order."; }
  outputs {
    value List<Profile> profiles source parameters.profiles;
    output Surface surface;
  }
  steps {
    operation loftSurface;
    arguments {
      profiles = inputs.profiles;
      ruled = false;
      solid = false;
    }
  }
  parameters {

    parameter List<Profile> profiles required;
  }
}
