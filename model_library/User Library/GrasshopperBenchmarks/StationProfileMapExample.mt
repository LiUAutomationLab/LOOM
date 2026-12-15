MT StationProfileMapExample {
  descriptor {
    version "0.7"; usage Template;
  }
  about { summary "Small executable typed-map proof: three MT-authored stations become three ordered circular profiles."; }
  outputs {
    value List<Station> stations source parameters.stations;
    static Method<Station, Profile> method source parameters.method;
    output List<Profile> profiles source steps.profilesOutput.value;
  }
  parameters {
    parameter List<Station> stations default [
      {index: 10, position: 0 m, radius: 1 m, normal: [1, 0, 0]},
      {index: 20, position: 2 m, radius: 1.5 m, normal: [1, 0, 0]},
      {index: 30, position: 5 m, radius: 0.75 m, normal: [1, 0, 0]}
    ];
    parameter Method<Station, Profile> method default Geometry.Profiles.StationToProfile;
  }

  steps {
    module Collections.Inputs.StationListInput stationsInput;
    module Collections.Maps.MapStationsToProfiles mapped;
    module Collections.Outputs.ProfileListOutput profilesOutput;

    stationsInput.value = inputs.stations;
    mapped.items = steps.stationsInput.value;
    mapped.method = inputs.method;
    profilesOutput.value = steps.mapped.results;
  }
}
