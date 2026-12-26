MT MeshAlign {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A mesh turned and moved so its longest direction lies along X, its thinnest along Z and its middle at the origin, the same way each time. rest sets it on the XY plane instead."; useWhen "Use it on a scan that came in at an odd angle, before you draw on it or fit a body over it."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Surface mesh required;
    parameter Boolean rest default false;
  }
  steps {
    operation meshAlign;
  }
}
