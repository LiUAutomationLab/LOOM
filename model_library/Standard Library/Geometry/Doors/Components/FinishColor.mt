MT FinishColor {
  descriptor { usage Template; }
  naturalLanguage { summary "Approximate display sRGB colours for a small RAL-labelled palette, not calibrated coating data."; }
  methodSignature {
    input String code source configuration.code;
    output String hex source algorithm.hex;
  }
  configuration {
    parameter String code default "RAL9006";
  }
  algorithm {
    check inputs.code == "RAL9006" or inputs.code == "RAL9010" or inputs.code == "RAL7016" or inputs.code == "RAL3000" or inputs.code == "RAL5010";
    let String hex = if inputs.code == "RAL9010" then "#efeee5" else if inputs.code == "RAL7016" then "#383e42" else if inputs.code == "RAL3000" then "#a72920" else if inputs.code == "RAL5010" then "#0e518d" else "#a5a5a5";
  }
}
