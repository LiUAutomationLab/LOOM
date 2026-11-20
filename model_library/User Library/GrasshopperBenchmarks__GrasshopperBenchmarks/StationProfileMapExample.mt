MT StationProfileMapExample {
  descriptor {
    version "0.7"; usage Template;
  }
  naturalLanguage { summary "Small executable typed-map proof: three MT-authored stations become three ordered circular profiles."; }
  methodSignature {
    input List<Station> stations source configuration.stations;
    static Method<Station, Profile> method source configuration.method;
    output List<Profile> profiles source algorithm.profilesOutput.value;
  }
  configuration {
    parameter List<Station> stations default [
      {index: 10, position: 0 m, radius: 1 m, normal: [1, 0, 0]},
      {index: 20, position: 2 m, radius: 1.5 m, normal: [1, 0, 0]},
      {index: 30, position: 5 m, radius: 0.75 m, normal: [1, 0, 0]}
    ];
    parameter Method<Station, Profile> method default Geometry.Profiles.StationToProfile;
  }

  algorithm {
    module Collections.Inputs.StationListInput stationsInput;
    module Collections.Loops.LoopStationsToProfiles mapped;
    module Collections.Outputs.ProfileListOutput profilesOutput;

    stationsInput.value = inputs.stations;
    mapped.items = algorithm.stationsInput.value;
    mapped.method = inputs.method;
    profilesOutput.value = algorithm.mapped.results;
  }
}
