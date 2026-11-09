MT LoftSurface {
  descriptor {
    version "0.4"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Open CASCADE loft through circles in the supplied order; ruled/open choices are explicit MT arguments."; }
  methodSignature {
    input List<Profile> profiles source configuration.profiles;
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
