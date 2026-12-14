MT RotateJoint {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "One revolute joint of a chain: turns the parts it carries about an axis by an angle, passing them on to the next joint. angleMin and angleMax are its stops: an angle outside them is an error that names the limit (a fold that opens 0 to 80 deg, an arm joint), so a drive or a sweep reports where the mechanism stops."; useWhen "Use it as one step in a chain to rotate carried parts about an axis before passing them to the next joint."; }
  methodSignature {
    values configuration;
    output List<Solid> posed source algorithm.posed;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter List<Solid> carried default [];
    parameter Line axis optional;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Angle angleMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle angleMax domain [-360 deg,360 deg] default 360 deg;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    let List<Solid> posed = [];
    for each item in inputs.solids {
      module Geometry.Joints.AsBuiltJoint own;   // the turn with its stops (an angle outside them is the joint's limit error)
      own.solid = item; own.kind = "revolute"; own.axis = inputs.axis; own.axisSolid = inputs.axisSolid; own.axisAt = inputs.axisAt;
      own.angle = inputs.angle; own.angleMin = inputs.angleMin; own.angleMax = inputs.angleMax;
      append own.solid to posed;
    }
    for each item in inputs.carried {
      module Geometry.Joints.AsBuiltJoint beyond;   // the turn with its stops (an angle outside them is the joint's limit error)
      beyond.solid = item; beyond.kind = "revolute"; beyond.axis = inputs.axis; beyond.axisSolid = inputs.axisSolid; beyond.axisAt = inputs.axisAt;
      beyond.angle = inputs.angle; beyond.angleMin = inputs.angleMin; beyond.angleMax = inputs.angleMax;
      append beyond.solid to posed;
    }
  }
}
