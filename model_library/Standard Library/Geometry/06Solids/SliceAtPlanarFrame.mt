MT SliceAtPlanarFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Extract a centred slab from a real solid using two parallel planes normal to the frame's local Y axis."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input PlanarFrame frame source configuration.frame;
    input Length thickness source configuration.thickness;
    output Solid solid source algorithm.slice.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter PlanarFrame frame required;
    parameter Length thickness domain [0.001 m, 1 m] default 0.03 m;
  }
  algorithm {
    let Real nx = -sin(inputs.frame.heading);
    let Real ny = cos(inputs.frame.heading);
    let Point origin = inputs.frame.origin;
    let Length halfThickness = inputs.thickness / 2;
    let Point first = {coordinates: [origin.coordinates[0] - nx * halfThickness, origin.coordinates[1] - ny * halfThickness, origin.coordinates[2]]};
    let Point last = {coordinates: [origin.coordinates[0] + nx * halfThickness, origin.coordinates[1] + ny * halfThickness, origin.coordinates[2]]};
    module Geometry.Planes.PlaneThroughPointNormal firstPlane;
    firstPlane.point = first; firstPlane.nx = nx; firstPlane.ny = ny; firstPlane.nz = 0;
    module Geometry.Planes.PlaneThroughPointNormal lastPlane;
    lastPlane.point = last; lastPlane.nx = -nx; lastPlane.ny = -ny; lastPlane.nz = 0;
    module Geometry.Solids.SolidBetweenPlanes slice;
    slice.solid = inputs.solid; slice.firstPlane = firstPlane.plane; slice.secondPlane = lastPlane.plane;
  }
}
