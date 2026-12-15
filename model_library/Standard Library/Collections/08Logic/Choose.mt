MT Choose<T> {
  descriptor {
    version "0.12"; usage Template;
  }
  about { summary "Gives one of two values depending on a condition: whenTrue if it holds, whenFalse if not. Switch a feature, a size or a material by a rule."; useWhen "Use it to select one of two values based on a Boolean condition, rather than just combining Boolean inputs."; }
  outputs {
    output T result source steps.result;
  }
  parameters {
    parameter Boolean condition required;
    parameter T whenTrue required;
    parameter T whenFalse required;
  }
  steps {
    let T result =
    if inputs.condition
    then inputs.whenTrue
    else inputs.whenFalse;
  }

}

