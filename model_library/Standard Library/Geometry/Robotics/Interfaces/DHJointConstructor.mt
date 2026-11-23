MT DHJointConstructor {
  descriptor { role Interface; }
  contract {
    interface Method construct {
      input String instanceName;
      input URJointSettings settings;
      input RigidFrame frame;
      input Length a;
      input Length d;
      input Angle alpha;
      input RotaryActuator spec;
      input List<RotaryActuator> following;
      input Length shift;
      input Length wall;
      output RigidFrame next;
      output RigidFrame mountFrame;
      output Solid stator;
      output Solid rotor;
      output Solid link;
    }
  }
}
