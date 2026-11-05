MT Choose<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  naturalLanguage { summary "Select between supplied values. Upstream arguments are already evaluated; use an if block to conditionally construct geometry."; }
  methodSignature {
    input Boolean condition source configuration.condition;
    input T whenTrue source configuration.whenTrue;
    input T whenFalse source configuration.whenFalse;
    output T result source algorithm.result;
  }
  configuration {
    parameter Boolean condition required;
    parameter T whenTrue required;
    parameter T whenFalse required;
  }
  algorithm {
    let T result =
    if inputs.condition
    then inputs.whenTrue
    else inputs.whenFalse;
  }

}

