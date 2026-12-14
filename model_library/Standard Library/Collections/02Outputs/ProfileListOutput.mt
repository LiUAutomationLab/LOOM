MT ProfileListOutput {
  descriptor {
    version "0.6"; usage Template;
  }
  naturalLanguage { summary "Expose an explicitly bound ordered Profile list as an output component. Order and profiles pass through unchanged."; }
  methodSignature {
    value List<Profile> value source configuration.value;
    output List<Profile> value source algorithm.bound;
  }
  configuration { parameter List<Profile> value default []; }
  algorithm {
    let List<Profile> bound = inputs.value;
  }
}
