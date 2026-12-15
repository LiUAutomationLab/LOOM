MT MapStationsToProfiles {
  descriptor {
    version "0.7"; usage Template;
  }
  about { summary "Configure a typed MT Map with a Station-to-Profile geometry adapter. Empty input produces empty results."; }
  outputs {
    value List<Station> items source parameters.items;
    static Method<Station, Profile> method source parameters.method;
    output List<Profile> results source steps.resultsOutput.value;
  }
  parameters {
    parameter List<Station> items default [];
    parameter Method<Station, Profile> method default Geometry.Profiles.StationToProfile;
  }

  steps {
    module Collections.Inputs.StationListInput itemsInput;
    module Collections.Maps.Map<Station, Profile> mapped;
    module Collections.Outputs.ProfileListOutput resultsOutput;

    itemsInput.value = inputs.items;
    mapped.items = steps.itemsInput.value;
    mapped.method = inputs.method;
    resultsOutput.value = steps.mapped.results;
  }
}
