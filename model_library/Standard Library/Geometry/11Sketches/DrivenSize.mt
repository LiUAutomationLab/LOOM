MT DrivenSize {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Reads a driven size of a sketch by its name, for later steps to use: plane is the sketch's plane and name the name given to the size in the sketch (ref distance P Q name:gap). A length is read from length, an angle from angle."; }
  outputs {
    output Length length;
    output Angle angle;
  }
  parameters {
    parameter Plane plane required;
    parameter String name required;
  }
  steps {
    operation drivenSize;
  }
}
