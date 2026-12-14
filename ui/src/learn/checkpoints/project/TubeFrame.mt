MT TubeFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "A hollow ring frame at a station of the fuselage, made the practical way: one Standard Library HollowTube, as long as the frame is thick, with the skin's radius at the station and a wall of depth. Same inputs and output as RingFrame, so a model can use either. Its outside is a cylinder, so in a taper it does not lean with the skin as RingFrame does."; }
  methodSignature {
    value List<Length> positions source configuration.positions;
    value List<Length> radii source configuration.radii;
    value List<Length> heights source configuration.heights;
    value Length station source configuration.station;
    value Length thickness source configuration.thickness;
    value Length depth source configuration.depth;
    output Solid solid source algorithm.tube.solid;
  }
  configuration {
    parameter List<Length> positions default [0 m, 2.5 m, 8 m, 12 m];
    parameter List<Length> radii default [0.25 m, 1 m, 1 m, 0.2 m];
    parameter List<Length> heights default [0 m, 0 m, 0 m, 0.6 m];
    parameter Length station default 6 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
    parameter Length depth domain [0.001 m, 1 m] default 0.08 m;
  }
  algorithm {
    // The skin at the middle of the frame.
    module FuselageTutorial.SkinAt skin;
    skin.positions = inputs.positions;
    skin.radii = inputs.radii;
    skin.heights = inputs.heights;
    skin.station = inputs.station;
    check inputs.depth < skin.radius;

    // A short tube along X, from the front of the frame to its back.
    module Geometry.Solids.HollowTube tube;
    tube.x1 = inputs.station - inputs.thickness / 2;
    tube.y1 = 0 m;
    tube.z1 = skin.height;
    tube.x2 = inputs.station + inputs.thickness / 2;
    tube.y2 = 0 m;
    tube.z2 = skin.height;
    tube.radius = skin.radius;
    tube.wall = inputs.depth;
  }
}
