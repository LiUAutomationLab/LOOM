MT EnginePair {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared engine/fairing and pylon builder for underwing, aft-fuselage and dorsal mounting. Family-specific placement is explicit MT."; }
  methodSignature {
    input List<PlanarFrame> mounts source configuration.mounts;
    input Length length source configuration.length;
    input String style source configuration.style;
    output List<Solid> pods source algorithm.pods;
    output List<Solid> pylons source algorithm.pylons;
  }
  configuration {
    parameter List<PlanarFrame> mounts required;
    parameter Length length domain [5 m, 80 m] default 24 m;
    parameter String style default "underwing";
  }
  algorithm {
    check inputs.style == "underwing" or inputs.style == "aft" or inputs.style == "dorsal";
    let Length podLength = (if inputs.style == "aft" then 0.09 else 0.10) * inputs.length;
    let Length radius = (if inputs.style == "aft" then 0.018 else if inputs.style == "dorsal" then 0.036 else 0.024) * inputs.length;
    let Length drop = 0.018 * inputs.length;
    let Length plateThickness = 0.0015 * inputs.length;
    let List<Solid> pods = [];
    let List<Solid> pylons = [];
    for each mount in inputs.mounts {
      let Real side = if mount.origin.coordinates[1] < 0 m then -1 else 1;
      let Length lateral = if inputs.style == "aft" then side * (0.02 * inputs.length + 0.65 * radius) else 0 m;
      let Length vertical = if inputs.style == "aft" then 0 m else (if inputs.style == "dorsal" then 1 else -1) * (radius + drop);
      module AircraftConfiguratorV2.library.Propulsion.EnginePod pod;
      pod.length = podLength; pod.radius = radius;
      module Geometry.Points.PointInPlanarFrame origin;
      origin.frame = mount; origin.x = -0.4 * podLength; origin.y = lateral; origin.z = vertical;
      module Geometry.Solids.PlaceSolidInXY placed;
      placed.solid = pod.solid; placed.origin = origin.point; placed.heading = mount.heading;
      append placed.solid to pods;
      let Length x0 = -0.15 * podLength;
      let Length x1 = 0.4 * podLength;
      let Length reach = if inputs.style == "aft" then lateral else (if inputs.style == "dorsal" then 1 else -1) * (drop + 0.12 * radius);
      let List<Point> corners = if inputs.style == "aft" then [{coordinates: [x0, 0 m, -plateThickness / 2]}, {coordinates: [x1, 0 m, -plateThickness / 2]}, {coordinates: [x1, reach, -plateThickness / 2]}, {coordinates: [x0, reach, -plateThickness / 2]}] else [{coordinates: [x0, plateThickness / 2, 0 m]}, {coordinates: [x1, plateThickness / 2, 0 m]}, {coordinates: [x1, plateThickness / 2, reach]}, {coordinates: [x0, plateThickness / 2, reach]}];
      module Geometry.Solids.PlateFromCorners plate;
      plate.corners = corners; plate.thickness = plateThickness;
      module Geometry.Solids.PlaceSolidInXY pylon;
      pylon.solid = plate.solid; pylon.origin = mount.origin; pylon.heading = mount.heading;
      append pylon.solid to pylons;
    }
  }
}
