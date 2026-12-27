# Whisper base (FP16) converted to OpenVINO IR, pinned to one Hugging Face
# revision. A fixed-output derivation so the model is a store path like any
# other input instead of a runtime download into ~/.cache.
{
  lib,
  stdenvNoCC,
  curl,
  cacert,
}:
let
  repo = "OpenVINO/whisper-base-fp16-ov";
  rev = "84fbe975a79a8c996fd32c036558f29e2db6670f";
  # Everything WhisperPipeline reads; README and .gitattributes are skipped.
  files = [
    "added_tokens.json"
    "config.json"
    "generation_config.json"
    "merges.txt"
    "normalizer.json"
    "openvino_decoder_model.bin"
    "openvino_decoder_model.xml"
    "openvino_detokenizer.bin"
    "openvino_detokenizer.xml"
    "openvino_encoder_model.bin"
    "openvino_encoder_model.xml"
    "openvino_tokenizer.bin"
    "openvino_tokenizer.xml"
    "preprocessor_config.json"
    "special_tokens_map.json"
    "tokenizer.json"
    "tokenizer_config.json"
    "vocab.json"
  ];
in
stdenvNoCC.mkDerivation {
  pname = "whisper-base-fp16-ov";
  version = "0-unstable-2026-05-13";

  dontUnpack = true;
  nativeBuildInputs = [ curl ];
  SSL_CERT_FILE = "${cacert}/etc/ssl/certs/ca-bundle.crt";

  installPhase = ''
    runHook preInstall
    mkdir -p "$out"
    for f in ${lib.escapeShellArgs files}; do
      curl --fail --location --retry 3 --silent --show-error \
        --output "$out/$f" "https://huggingface.co/${repo}/resolve/${rev}/$f"
    done
    runHook postInstall
  '';

  outputHashMode = "recursive";
  outputHash = "sha256-Dz7KeMBsCpYj78FcI4DWbkAswxZ0a71qpx9R4OdMulU=";

  meta = {
    description = "Whisper base speech recognition model (FP16 OpenVINO IR)";
    homepage = "https://huggingface.co/${repo}";
    license = lib.licenses.mit;
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
  };
}
