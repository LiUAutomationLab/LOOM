MT ChannelFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Replaceable channel frame, assembled from the shared MT profile-member builder."; }
  methodSignature {
    implements Geometry.Doors.Interfaces.FrameConstructor {
      width source configuration.width;
      height source configuration.height;
      faceWidth source configuration.faceWidth;
      depth source configuration.depth;
      gauge source configuration.gauge;
      solids source algorithm.frame.solids;
    }
  }
  configuration {
    parameter Length width default 4 m;
    parameter Length height default 4 m;
    parameter Length faceWidth default 140 mm;
    parameter Length depth default 90 mm;
    parameter Length gauge default 5 mm;
  }
  algorithm {
    module Geometry.Doors.Components.FrameAssembly frame;
    frame.width = inputs.width;
    frame.height = inputs.height;
    frame.faceWidth = inputs.faceWidth;
    frame.depth = inputs.depth;
    frame.gauge = inputs.gauge;
    frame.profile = "Channel";
  }
}
