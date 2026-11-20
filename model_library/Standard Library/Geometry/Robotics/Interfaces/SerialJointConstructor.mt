MT SerialJointConstructor {
  descriptor { classId "eacea126d51ed4c4f3a74da27089d29aa356a06fb4a085b8148ab6848264ade3"; role Interface; }
  contract {
    interface Method construct {
      input String instanceName;
      input RobotJoint settings;
      input RigidFrame frame;
      input String nextAxis;
      input Boolean vertical;
      input Boolean hasNext;
      input Method<Length,RotaryActuator> nextActuator;
      input Length wall;
      input Length clearance;
      output Solid stator;
      output Solid rotor;
      output Solid link;
      output RigidFrame next;
      output RotaryActuator spec;
    }
  }
}
