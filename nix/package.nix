{
  lib,
  stdenvNoCC,
  callPackage,
  makeWrapper,
  python3,
  wayland-scanner,
  libxkbcommon,
  pipewire,
}:
let
  python = python3.withPackages (ps: [
    ps.numpy
    ps.openvino-genai
    ps.pywayland
  ]);
  model = callPackage ./model.nix { };
  xkbcommon = "${lib.getLib libxkbcommon}/lib/libxkbcommon.so.0";
in
stdenvNoCC.mkDerivation {
  pname = "hark";
  version = "0.1.0";
  # Only what the build reads, so editing docs or modules does not rebuild it.
  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [
      (lib.fileset.fileFilter (f: f.hasExt "py") ../hark)
      (lib.fileset.fileFilter (f: f.hasExt "py") ../tests)
    ];
  };
  nativeBuildInputs = [
    makeWrapper
    python
  ];

  doCheck = true;
  checkPhase = ''
    runHook preCheck
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" python -m unittest discover -s tests -v
    runHook postCheck
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p "$out/share/hark" "$out/bin"
    cp -R hark "$out/share/hark/hark"
    chmod -R u+w "$out/share/hark"
    protocol="$out/share/hark/hark/protocol"
    # The scanner probes pkg-config for a default wayland.xml before parsing
    # arguments; both inputs are explicit, so make that probe fail cleanly.
    PKG_CONFIG=false python -m pywayland.scanner \
      -i ${../protocol/virtual-keyboard-unstable-v1.xml} \
         ${wayland-scanner}/share/wayland/wayland.xml \
      -o "$protocol"
    # Reuse pywayland's own core protocol classes (pywayland.client already
    # loads them) instead of a second generated copy.
    echo 'from pywayland.protocol.wayland import WlSeat, WlSeatProxy  # noqa: F401' > "$protocol/wayland.py"
    touch "$protocol/__init__.py"
    # The store is read-only and the wrapper disables bytecode writes, so ship
    # bytecode; unchecked-hash .pyc files skip the source mtime check.
    python -m compileall -q --invalidation-mode unchecked-hash "$out/share/hark/hark"
    # -P: without it `-m` imports from the current directory first, so running
    # hark inside this repository would load the unbuilt source.
    makeWrapper ${python}/bin/python "$out/bin/hark" \
      --unset LD_LIBRARY_PATH \
      --set PYTHONPATH "$out/share/hark" \
      --set PYTHONDONTWRITEBYTECODE 1 \
      --set HARK_XKBCOMMON_LIB ${xkbcommon} \
      --set-default HARK_MODEL ${model} \
      --prefix PATH : ${lib.makeBinPath [ pipewire ]} \
      --add-flags "-P -m hark"
    runHook postInstall
  '';

  passthru = { inherit model; };

  meta = {
    description = "Push-to-talk dictation into the focused window (Whisper through OpenVINO)";
    license = lib.licenses.mit;
    mainProgram = "hark";
    platforms = [ "x86_64-linux" ];
  };
}
