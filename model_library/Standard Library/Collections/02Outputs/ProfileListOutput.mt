MT ProfileListOutput {
  descriptor {
    version "0.6"; usage Template;
  }
  about { summary "Expose an explicitly bound ordered Profile list as an output component. Order and profiles pass through unchanged."; }
  outputs {
    value List<Profile> value source parameters.value;
    output List<Profile> value source steps.bound;
  }
  parameters { parameter List<Profile> value default []; }
  steps {
    let List<Profile> bound = inputs.value;
  }
}
