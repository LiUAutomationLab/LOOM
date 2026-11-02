MT PointXYZ {
  descriptor { version "0.16"; usage Template; implementation Primitive; }
  methodSignature {
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    output Point point;
    objectMapping { x = coordinates[0]; y = coordinates[1]; z = coordinates[2]; }
  }
  configuration {
    parameter Length x domain [-1000 m,1000 m] default 0 m;
    parameter Length y domain [-1000 m,1000 m] default 0 m;
    parameter Length z domain [-1000 m,1000 m] default 0 m;
  }
  primitive {
    operation pointXYZ;
    arguments { x = inputs.x; y = inputs.y; z = inputs.z; }
  }
}
