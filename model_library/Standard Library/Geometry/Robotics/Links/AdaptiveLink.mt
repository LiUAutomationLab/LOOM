MT AdaptiveLink {
  descriptor { classId "da6c3bc9843b42227d9246e50e46249beba164bcf7c27f8eb487581774d98833"; usage Template; }
  naturalLanguage { summary "Link geometry is driven by both adjacent actuator interfaces: output adapter, hollow body and next-actuator receiving housing. Installation seat volumes are removed explicitly in MT."; }
  methodSignature {
    input RobotLinkRequest item source configuration.item;
    input Length offset source configuration.offset;
    input Boolean circular source configuration.circular;
    output Solid result source algorithm.result;
  }
  configuration {
    parameter RobotLinkRequest item required;
    parameter Length offset default 0 m;
    parameter Boolean circular default false;
  }
  algorithm {
    let RotaryActuator s = inputs.item.actuator;
    let Length wall = inputs.item.wall;
    let Length mountRadius = s.outputRadius + wall + s.clearance;
    module Geometry.Solids.DrilledFlange adapter;
    adapter.outerRadius = mountRadius; adapter.innerRadius = s.boreRadius + s.clearance;
    adapter.start = -s.outputProjection - wall; adapter.end = -s.outputProjection;
    adapter.boltRadius = s.outputBoltRadius; adapter.holeRadius = s.outputHoleRadius + 0.00025 m;
    adapter.holeCount = s.outputBoltCount; adapter.phase = s.outputPhase;
    module Geometry.Solids.PlaceSolidInFrame startMount;
    startMount.solid = adapter.solid; startMount.origin = inputs.item.start.origin; startMount.axes = inputs.item.start.axes;
    let List<Length> p = inputs.item.start.origin.coordinates;
    let Point a = {coordinates: [p[k] + inputs.item.start.axes[0][k] * (0.45 * mountRadius) + inputs.item.start.axes[2][k] * (-s.outputProjection - wall / 2) for k in range(3)]};
    let List<Solid> endSolids = [];
    let List<Point> ends = [];
    let List<Length> bores = [s.boreRadius];
    let List<Solid> exclusions = [];
    module Geometry.Robotics.Actuators.ActuatorVolumes currentEnvelope;
    currentEnvelope.spec = s; currentEnvelope.extra = s.clearance;
    module Geometry.Solids.PlaceSolidInFrame currentFixed;
    currentFixed.solid = currentEnvelope.stator; currentFixed.origin = inputs.item.fixed.origin; currentFixed.axes = inputs.item.fixed.axes;
    module Geometry.Solids.PlaceSolidInFrame currentRotor;
    currentRotor.solid = currentEnvelope.rotor; currentRotor.origin = inputs.item.start.origin; currentRotor.axes = inputs.item.start.axes;
    append currentFixed.solid to exclusions; append currentRotor.solid to exclusions;
    if count(inputs.item.following) > 0 {
      let RotaryActuator next = inputs.item.following[0];
      append next.boreRadius to bores;
      module Geometry.Robotics.Links.ActuatorCarrier receiving;
      receiving.spec = next; receiving.wall = wall;
      module Geometry.Solids.PlaceSolidInFrame carrier;
      carrier.solid = receiving.solid; carrier.origin = inputs.item.end.origin; carrier.axes = inputs.item.end.axes;
      append carrier.solid to endSolids;
      let List<Real> dz = inputs.item.end.axes[2];
      let List<Real> toward = [(p[k] - inputs.item.end.origin.coordinates[k]) / 1 m for k in range(3)];
      let Real projection = toward[0] * dz[0] + toward[1] * dz[1] + toward[2] * dz[2];
      let List<Real> radial = [toward[k] - projection * dz[k] for k in range(3)];
      let Real radialSquared = radial[0] * radial[0] + radial[1] * radial[1] + radial[2] * radial[2];
      module Collections.Math.SquareRootReal norm;
      norm.value = radialSquared;
      let List<Real> direction = if radialSquared < 0.000001 then inputs.item.end.axes[0] else [v / norm.root for v in radial];
      let Real ux = direction[0] * inputs.item.end.axes[0][0] + direction[1] * inputs.item.end.axes[0][1] + direction[2] * inputs.item.end.axes[0][2];
      let Real uy = direction[0] * inputs.item.end.axes[1][0] + direction[1] * inputs.item.end.axes[1][1] + direction[2] * inputs.item.end.axes[1][2];
      let Real ax = if ux < 0 then -ux else ux;
      let Real ay = if uy < 0 then -uy else uy;
      let Real maximum = if ax > ay then ax else ay;
      let Length squareDistance = next.bodyHalfWidth / maximum;
      let Length boundary = if squareDistance < next.bodyRadius then squareDistance else next.bodyRadius;
      let Length radius = boundary + next.clearance + wall / 2;
      let Point b = {coordinates: [inputs.item.end.origin.coordinates[k] + direction[k] * radius + dz[k] * (0.6 * next.bodyLength) for k in range(3)]};
      append b to ends;
      module Geometry.Robotics.Actuators.ActuatorVolumes nextEnvelope;
      nextEnvelope.spec = next; nextEnvelope.extra = next.clearance;
      module Geometry.Boolean.BooleanUnion envelope;
      envelope.target = nextEnvelope.stator; envelope.tool = nextEnvelope.rotor;
      module Geometry.Solids.PlaceSolidInFrame positionedEnvelope;
      positionedEnvelope.solid = envelope.solid; positionedEnvelope.origin = inputs.item.end.origin; positionedEnvelope.axes = inputs.item.end.axes;
      append positionedEnvelope.solid to exclusions;
    } else {
      module Geometry.Solids.DrilledFlange tool;
      tool.outerRadius = 0.028 m; tool.innerRadius = 0.008 m; tool.start = -wall / 2; tool.end = wall / 2;
      tool.boltRadius = 0.02 m; tool.holeRadius = 0.0025 m; tool.holeCount = 4; tool.phase = 45 deg;
      module Geometry.Solids.PlaceSolidInFrame toolMount;
      toolMount.solid = tool.solid; toolMount.origin = inputs.item.end.origin; toolMount.axes = inputs.item.end.axes;
      append toolMount.solid to endSolids;
      let Point b = {coordinates: [inputs.item.end.origin.coordinates[k] - inputs.item.end.axes[0][k] * 0.012 m for k in range(3)]};
      append b to ends;
    }
    let Point b = ends[0];
    let Length bore = if count(bores) > 1 and bores[1] > bores[0] then bores[1] else bores[0];
    let Length minimumWidth = 2 * bore + 4 * wall;
    let Length interfaceRadius = if count(inputs.item.following) > 0 and inputs.item.following[0].bodyRadius < s.outputRadius then inputs.item.following[0].bodyRadius else s.outputRadius;
    let Length roundWidth = 1.6 * interfaceRadius;
    let Length width = if inputs.circular and roundWidth > minimumWidth then roundWidth else minimumWidth;
    check width < 1.8 * mountRadius;
    let List<Solid> bodies = [];
    if inputs.offset == 0 m {
      module Geometry.Solids.HollowTubeBetween body;
      body.first = a; body.last = b; body.width = width; body.height = 0.8 * width; body.wall = wall; body.circular = inputs.circular;
      append body.solid to bodies;
    } else {
      let Point middle = {coordinates: [(a.coordinates[k] + b.coordinates[k]) / 2 + inputs.item.start.axes[1][k] * inputs.offset for k in range(3)]};
      if inputs.circular {
        module Geometry.Solids.HollowElbowBetween elbow;
        elbow.first = a; elbow.middle = middle; elbow.last = b; elbow.radius = width / 2; elbow.wall = wall;
        append elbow.solid to bodies;
      } else {
        module Geometry.Solids.HollowTubeBetween first;
        first.first = a; first.last = middle; first.width = width; first.height = 0.8 * width; first.wall = wall;
        module Geometry.Solids.HollowTubeBetween second;
        second.first = middle; second.last = b; second.width = width; second.height = 0.8 * width; second.wall = wall;
        module Geometry.Boolean.BooleanUnion elbow;
        elbow.target = first.solid; elbow.tool = second.solid;
        append elbow.solid to bodies;
      }
    }
    let Solid beam = bodies[0];
    if inputs.circular {
      module Geometry.Solids.Sphere cuff;
      cuff.center = b; cuff.radius = width / 2 + wall / 2;
      module Geometry.Boolean.BooleanUnion rounded;
      rounded.target = beam; rounded.tool = cuff.solid;
      append rounded.solid to bodies;
    }
    module Geometry.Boolean.BooleanUnion startJoined;
    startJoined.target = startMount.solid; startJoined.tool = bodies[count(bodies) - 1];
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = startJoined.solid; joined.tool = endSolids[0];
    let List<Solid> stages = [joined.solid];
    for each tool in exclusions {
      let Solid previous = stages[count(stages) - 1];
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = tool;
      append cut.solid to stages;
    }
    let Solid result = stages[count(stages) - 1];
  }
}
