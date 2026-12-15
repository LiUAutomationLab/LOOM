MT GearRatio {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The ratio of two gears, read from the teeth of the parts themselves: driver teeth over follower teeth, negative for kind external because the follower then turns the other way. Bind the ratio of a Motion link to it: change the teeth of a gear and the motion follows."; useWhen "Use it when two parts are gears, sprockets or toothed pulleys and a joint of one should follow the other."; }
  outputs {
    output Real ratio;
  }
  parameters {
    parameter Solid driver required;
    parameter Solid follower required;
    parameter String kind domain ["external", "internal", "belt"] default "external";
  }
  steps {
    operation gearRatio;
  }
}
