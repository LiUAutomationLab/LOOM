MT MapStationsToProfiles {
  descriptor {
    version "0.7"; usage Template; deprecated true;
  }
  naturalLanguage { summary "Configure a typed MT Map with a Station-to-Profile geometry adapter. Empty input produces empty results."; }
  methodSignature {
    input List<Station> items source configuration.items;
    static Method<Station, Profile> method source configuration.method;
    output List<Profile> results source algorithm.resultsOutput.value;
  }
  configuration {
    parameter List<Station> items default [];
    parameter Method<Station, Profile> method default Geometry.Profiles.StationToProfile;
  }

  algorithm {
    module Collections.Inputs.StationListInput itemsInput;
    module Collections.Loop<Station, Profile> mapped;
    module Collections.Outputs.ProfileListOutput resultsOutput;

    itemsInput.value = inputs.items;
    mapped.items = algorithm.itemsInput.value;
    mapped.method = inputs.method;
    resultsOutput.value = algorithm.mapped.results;
  }
}
