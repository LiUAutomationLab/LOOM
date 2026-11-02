MT CollectionLogicProof {
  descriptor { version "0.12"; usage Template; }
  naturalLanguage { summary "Inspectable MT loops, strict Dispatch, Interleave and genuinely conditional native joint construction."; }
  methodSignature {
    value List<Integer> positions source configuration.positions;
    value Boolean includeJoints source configuration.includeJoints;
    value Length jointRadius source configuration.jointRadius;
    output Curve path source geometry.path.curve;
    output List<Point> points source geometry.points;
    output List<Solid> joints source geometry.joints;
  }
  configuration {
    parameter List<Integer> positions default [0,1,2,3];
    parameter Boolean includeJoints default true;
    parameter Length jointRadius domain [0.001 m,1 m] default 0.1 m;
  }
  collections {
    module Collections.Inputs.BooleanInput jointSwitch { value = inputs.includeJoints; };
    let List<Boolean> mask = [];
    for each index in range(count(inputs.positions)) {
      append index % 2 == 0 to mask;
    }
    module Collections.Lists.Dispatch<Integer> partitioned {
      items = inputs.positions; mask = collections.mask;
    };
    module Collections.Lists.Interleave<Integer> woven {
      left = collections.partitioned.matched; right = collections.partitioned.unmatched;
    };
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    let List<Point> points = [];
    let List<Solid> joints = [];
    for each position in collections.woven.results {
      module Geometry.Points.PointXYZ point { x = position * 1 m; y = 0 m; z = 0 m; };
      append point.point to points;
      if collections.jointSwitch.value {
        module Geometry.Solids.Sphere joint { center = point.point; radius = inputs.jointRadius; };
        append joint.solid to joints;
      }
    }
    module Geometry.Curves.Polyline path { points = geometry.points; };
  }
}
