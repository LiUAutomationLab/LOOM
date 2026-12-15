MT Handrail {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A handrail of round tube: click the points on the floor it runs along, or on the noses of a stair. A post stands at each point and between them so that none are further apart than asked; the top rail is mitred at the corners, the posts are cut to its round, and middle rails and a toe board go between the posts. Every piece is a frame member with its own line in the cut list. A height, a toe board or a missing middle rail outside EN ISO 14122-3 is told. Posts and top rail are checked with 300 N per metre sideways: at most 30 mm of bend, a hand calculation without the fixing to the floor."; useWhen "Use it along a platform, a walkway or a stair."; }
  outputs {
    output List<Solid> members;
    output Integer posts;
    output Real utilisation;
  }
  parameters {
    parameter List<Point> points required;
    parameter Boolean closed default false;
    parameter Length height domain [0.5 m,2 m] default 1.1 m;
    parameter Length postPitch domain [0.3 m,3 m] default 1.5 m;
    parameter Integer middleRails domain [0,5] default 1;
    parameter Length toeBoard domain [0 m,0.3 m] default 0 mm;
    parameter String railSize domain specNames("frame_profiles") default "CHS 42.4x3.2";
    parameter String middleSize domain specNames("frame_profiles") default "CHS 33.7x3.2";
    parameter String material default "Steel";
    parameter Real yieldStrength domain [0,3000] default 0;
    parameter Real safetyFactor domain [1,10] default 1.5;
    parameter String colour default "";
  }
  steps {
    operation handrail;
  }
}
